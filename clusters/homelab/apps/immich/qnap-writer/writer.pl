#!/usr/bin/perl
# Inactive single-writer supervisor for the preseeded Immich Valkey directory.
use strict;
use warnings;
use Errno qw(EINTR ENOENT);
use Fcntl qw(O_RDONLY O_WRONLY O_RDWR O_CREAT O_EXCL O_NOFOLLOW LOCK_EX LOCK_NB S_ISDIR S_ISREG);
use IO::Handle;
use POSIX qw(WIFEXITED WEXITSTATUS);

sub reject { die "Valkey QNAP writer guard rejected\n"; }

sub primary_gid {
    my ($groups) = @_;
    my ($primary) = split /\s+/, $groups;
    reject() unless defined($primary) && $primary =~ /\A[0-9]+\z/;
    return 0 + $primary;
}

sub require_absent {
    my ($path) = @_;
    $! = 0;
    my @info = lstat($path);
    reject() if @info || $! != ENOENT;
}

sub private_path {
    my ($path, $kind, $mode, $uid, $gid, $device) = @_;
    my @info = lstat($path);
    reject() unless @info && (!defined($uid) || $info[4] == $uid)
        && (!defined($gid) || $info[5] == $gid)
        && (!defined($mode) || ($info[2] & 07777) == $mode)
        && ($kind eq 'dir' ? S_ISDIR($info[2])
            : S_ISREG($info[2]) && $info[3] == 1)
        && (!defined($device) || $info[0] == $device);
    return @info;
}

sub mount_contract {
    my ($text, $point) = @_;
    my @matches;
    for my $line (split /\n/, $text) {
        my ($before, $after) = split / - /, $line, 2;
        reject() unless defined $after;
        my @left = split / /, $before;
        my @right = split / /, $after;
        reject() unless @left >= 6 && @right >= 3;
        my $path = $left[4];
        $path =~ s/\\([0-7]{3})/chr(oct($1))/ge;
        reject() if index($path, $point . '/') == 0;
        next unless $path eq $point;
        push @matches, 1;
        reject() unless $right[0] eq 'nfs4' || $right[0] eq 'nfs';
        my %options = map { $_ => 1 } split /,/, $left[5] . ',' . $right[2];
        my @versions = grep { /\A(?:nfsvers|vers)=/ } keys %options;
        reject() unless @versions == 1
            && ($options{'vers=4.1'} || $options{'nfsvers=4.1'})
            && $options{hard} && $options{rw} && !$options{ro}
            && $options{'local_lock=none'};
        reject() if grep { $options{$_} }
            qw(soft softerr softreval nolock local_lock=all local_lock=flock local_lock=posix);
    }
    reject() unless @matches == 1;
}

sub read_small {
    my ($path, $limit) = @_;
    $limit //= 65536;
    my @before = lstat($path);
    sysopen(my $file, $path, O_RDONLY | O_NOFOLLOW) or reject();
    my @opened = stat($file);
    reject() unless @before && $opened[0] == $before[0] && $opened[1] == $before[1];
    my $value = '';
    while (length($value) <= $limit) {
        my $count = sysread($file, my $chunk, 4096);
        reject() unless defined $count;
        last if $count == 0;
        $value .= $chunk;
    }
    close($file) or reject();
    reject() unless defined($value) && length($value) <= $limit;
    return $value;
}

sub manifest_members {
    my ($data, $uid, $gid, $device) = @_;
    my $aof = "$data/appendonlydir";
    my @aof_dir = private_path($aof, 'dir', 0700, $uid, $gid, $device);
    my $manifest = "$aof/appendonly.aof.manifest";
    private_path($manifest, 'file', 0600, $uid, $gid, $device);
    my $text = read_small($manifest);
    $text =~ s/\n\z//;
    reject() unless length($text) && $text !~ /\n\n/ && $text !~ /\A\n|\n\z/ && $text !~ /\r/;
    my (@members, %seen, $bases);
    for my $line (split /\n/, $text) {
        my ($name, $sequence, $type) = $line =~ /^file ([A-Za-z0-9_.-]+) seq ([0-9]+) type ([bih])\z/;
        reject() unless defined($name) && $name ne '.' && $name ne '..'
            && !$seen{$name}++ && $sequence > 0;
        $bases++ if $type eq 'b';
        my $path = "$aof/$name";
        my @info = private_path($path, 'file', 0600, $uid, $gid, $device);
        push @members, [$name, $type, $info[7]];
    }
    reject() unless @members && ($bases // 0) == 1;
    my ($base) = grep { $_->[1] eq 'b' } @members;
    reject() unless $base->[0] =~ /\Aappendonly\.aof\.[0-9]+\.base\.aof\z/;
    my $base_path = "$aof/$base->[0]";
    my @base_before = lstat($base_path);
    sysopen(my $base_file, $base_path, O_RDONLY | O_NOFOLLOW) or reject();
    my @base_opened = stat($base_file);
    reject() unless $base_opened[0] == $base_before[0] && $base_opened[1] == $base_before[1]
        && $base_opened[7] == $base->[2];
    # A RESP rewrite of an empty store can emit zero bytes. Require actual
    # EOF for that case, then validate the complete manifest as usual.
    my $first;
    my $count = sysread($base_file, $first, 1);
    close($base_file) or reject();
    reject() unless defined($count) && ($base->[2] == 0
        ? $count == 0
        : $count == 1 && $first eq '*');
    opendir(my $dir, $aof) or reject();
    my @entries = sort grep { $_ ne '.' && $_ ne '..' } readdir($dir);
    closedir($dir) or reject();
    my @expected = sort ('appendonly.aof.manifest', map { $_->[0] } @members);
    reject() unless join("\0", @entries) eq join("\0", @expected);
    return ($manifest, @members);
}

sub store_layout {
    my ($data, $uid, $gid, $mount_root, $allow_marker) = @_;
    $mount_root //= '/data';
    my @root = private_path($mount_root, 'dir', undef, $uid, $gid, undef);
    my @data = private_path($data, 'dir', 0700, $uid, $gid, $root[0]);
    my $device = $data[0];
    private_path("$data/dump.rdb", 'file', 0600, $uid, $gid, $device);
    private_path("$data/writer.lock", 'file', 0600, $uid, $gid, $device);
    if ($allow_marker) {
        private_path("$data/writer.active", 'file', 0600, $uid, $gid, $device);
    } else {
        require_absent("$data/writer.active");
    }
    manifest_members($data, $uid, $gid, $device);
    opendir(my $dir, $data) or reject();
    my @entries = sort grep { $_ ne '.' && $_ ne '..' } readdir($dir);
    closedir($dir) or reject();
    my $expected = $allow_marker
        ? "appendonlydir\0dump.rdb\0writer.active\0writer.lock"
        : "appendonlydir\0dump.rdb\0writer.lock";
    reject() unless join("\0", @entries) eq $expected;
    return $device;
}

sub preflight_paths {
    my ($data, $uid, $gid, $mount_root) = @_;
    $mount_root //= '/data';
    my @root = private_path($mount_root, 'dir', undef, $uid, $gid, undef);
    my @data = private_path($data, 'dir', 0700, $uid, $gid, $root[0]);
    private_path("$data/writer.lock", 'file', 0600, $uid, $gid, $data[0]);
    require_absent("$data/writer.active");
    return $data[0];
}

sub run_quiet {
    my ($program, $cwd, @args) = @_;
    my $pid = fork();
    reject() unless defined $pid;
    if ($pid == 0) {
        open(STDIN, '<', '/dev/null') or POSIX::_exit(125);
        open(STDOUT, '>', '/dev/null') or POSIX::_exit(125);
        open(STDERR, '>', '/dev/null') or POSIX::_exit(125);
        chdir($cwd) or POSIX::_exit(125) if defined $cwd;
        exec {$program} $program, @args or POSIX::_exit(125);
    }
    while (1) {
        my $result = waitpid($pid, 0);
        next if $result == -1 && $! == EINTR;
        reject() unless $result == $pid && WIFEXITED($? ) && WEXITSTATUS($?) == 0;
        return;
    }
}

sub integrity_check {
    my ($data, $checker_rdb, $checker_aof, $uid, $gid, $device, $mount_root) = @_;
    store_layout($data, $uid, $gid, $mount_root, 1);
    my ($manifest) = manifest_members($data, $uid, $gid, $device);
    # Never pass --fix: both checks are read-only and cover the complete manifest.
    run_quiet($checker_rdb, $data, "$data/dump.rdb");
    run_quiet($checker_aof, "$data/appendonlydir", $manifest);
}

sub acquire_lock {
    my ($path, $uid, $gid, $device) = @_;
    my @before = private_path($path, 'file', 0600, $uid, $gid, $device);
    sysopen(my $lock, $path, O_RDWR | O_NOFOLLOW) or reject();
    my @opened = stat($lock);
    reject() unless $opened[0] == $before[0] && $opened[1] == $before[1];
    flock($lock, LOCK_EX | LOCK_NB) or reject();
    return $lock;
}

sub create_marker {
    my ($path, $directory, $uid, $gid, $device) = @_;
    sysopen(my $marker, $path, O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW, 0600) or reject();
    my @info = stat($marker);
    reject() unless $info[4] == $uid && $info[5] == $gid
        && ($info[2] & 07777) == 0600 && $info[3] == 1 && $info[0] == $device;
    print {$marker} "immich-valkey-writer pid=$$\n" or reject();
    $marker->sync or reject();
    run_quiet('sync', undef, '-f', $directory);
    return $marker;
}

sub marker_is_ours {
    my ($path, $marker, $uid, $gid, $device) = @_;
    my @ours = stat($marker);
    my @current = private_path($path, 'file', 0600, $uid, $gid, $device);
    reject() unless $ours[0] == $current[0] && $ours[1] == $current[1];
}

sub valkey_command {
    my ($data) = @_;
    return ('valkey-server', '--dir', $data, '--dbfilename', 'dump.rdb',
        '--appenddirname', 'appendonlydir', '--appendonly', 'yes',
        '--appendfsync', 'always', '--aof-use-rdb-preamble', 'no',
        '--aof-load-truncated', 'no', '--save', '', '--daemonize', 'no');
}

sub supervise {
    my ($data, $marker, $lock, $uid, $gid, $device, $rdb, $aof, $mount_root, @command) = @_;
    my ($child, $signal);
    local $SIG{TERM} = sub { $signal ||= 'TERM'; kill $signal, $child if defined $child; };
    local $SIG{INT} = sub { $signal ||= 'INT'; kill $signal, $child if defined $child; };
    $child = fork();
    reject() unless defined $child;
    if ($child == 0) {
        $SIG{TERM} = $SIG{INT} = 'DEFAULT';
        open(STDIN, '<', '/dev/null') or POSIX::_exit(125);
        open(STDOUT, '>', '/dev/null') or POSIX::_exit(125);
        open(STDERR, '>', '/dev/null') or POSIX::_exit(125);
        exec {$command[0]} @command or POSIX::_exit(125);
    }
    kill $signal, $child if defined $signal;
    my $status;
    while (1) {
        my $result = waitpid($child, 0);
        next if $result == -1 && $! == EINTR;
        reject() unless $result == $child;
        $status = $?;
        undef $child;
        last;
    }
    reject() unless WIFEXITED($status) && WEXITSTATUS($status) == 0;
    run_quiet('sync', undef, '-f', $data);
    integrity_check($data, $rdb, $aof, $uid, $gid, $device, $mount_root);
    run_quiet('sync', undef, '-f', $data);
    marker_is_ours("$data/writer.active", $marker, $uid, $gid, $device);
    unlink("$data/writer.active") or reject();
    run_quiet('sync', undef, '-f', $data);
    close($marker) or reject();
    close($lock) or reject();
}

sub run_guard {
    my ($data, $uid, $gid, $tools) = @_;
    reject() if @ARGV;
    my $real_groups = $(;
    my $effective_groups = $);
    reject() unless $uid != 0 && $gid != 0 && $< == $uid && $> == $uid
        && primary_gid($real_groups) == $gid && primary_gid($effective_groups) == $gid;
    umask 0077;
    mount_contract(read_small('/proc/self/mountinfo', 1048576), '/data');
    my $device = preflight_paths($data, $uid, $gid, '/data');
    my $lock = acquire_lock("$data/writer.lock", $uid, $gid, $device);
    require_absent("$data/writer.active");
    my $marker = create_marker("$data/writer.active", $data, $uid, $gid, $device);
    integrity_check($data, $tools->{rdb}, $tools->{aof}, $uid, $gid, $device, '/data');
    supervise($data, $marker, $lock, $uid, $gid, $device,
        $tools->{rdb}, $tools->{aof}, '/data', valkey_command($data));
}

unless (caller) {
    eval { run_guard('/data/immich-valkey', 65534, 65534,
        { rdb => 'valkey-check-rdb', aof => 'valkey-check-aof' }); 1 }
        or do { print STDERR "Valkey QNAP writer blocked; preserve the persistent guard state.\n"; exit 125; };
}
1;
