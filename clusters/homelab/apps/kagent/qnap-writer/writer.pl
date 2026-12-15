#!/usr/bin/perl
# Durable writer supervisor. No initdb, ownership repair, transfer or automatic takeover.
use strict;
use warnings;
use Fcntl qw(O_RDONLY O_RDWR O_CREAT O_EXCL O_NOFOLLOW F_SETLK F_WRLCK SEEK_SET S_ISREG S_ISDIR);
use Errno qw(EINTR ENOENT);
use JSON::PP;
use IO::Handle;
use POSIX qw(uname);

sub reject { die "qnap writer guard rejected\n"; }

sub read_small {
    my ($path, $limit) = @_;
    $limit //= 16384;
    open(my $file, '<', $path) or reject();
    local $/;
    my $value = <$file>;
    close($file) or reject();
    reject() unless defined($value) && length($value) <= $limit;
    return $value;
}

sub private_path {
    my ($path, $kind, $mode, $uid, $gid, $device) = @_;
    my @info = lstat($path);
    reject() unless @info && $info[4] == $uid && $info[5] == $gid
        && (!defined($mode) || ($info[2] & 07777) == $mode)
        && ($kind eq 'dir' ? S_ISDIR($info[2]) : S_ISREG($info[2]) && $info[3] == 1)
        && (!defined($device) || $info[0] == $device);
    return @info;
}

sub require_absent {
    my ($path) = @_;
    $! = 0;
    my @info = lstat($path);
    reject() if @info || $! != ENOENT;
}

sub approval {
    my ($text) = @_;
    my $value = eval { JSON::PP->new->decode($text) };
    reject() if $@ || ref($value) ne 'HASH';
    my @keys = qw(format state approval_id fence_id pvc_uid pv_uid volume_id system_identifier nfs_source seed_sha256);
    reject() unless join(',', sort keys %$value) eq join(',', sort @keys);
    reject() unless $value->{format} eq 'kagent-postgres-qnap-v1' && $value->{state} eq 'approved';
    for my $key (qw(approval_id fence_id pvc_uid pv_uid volume_id)) {
        reject() unless !ref($value->{$key}) && $value->{$key} =~ /\A[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\z/;
    }
    reject() unless !ref($value->{system_identifier}) && $value->{system_identifier} =~ /\A[1-9][0-9]{0,19}\z/;
    reject() unless !ref($value->{seed_sha256}) && $value->{seed_sha256} =~ /\A[0-9a-f]{64}\z/;
    reject() unless !ref($value->{nfs_source}) && $value->{nfs_source} =~ m{\A[0-9.]+:/[A-Za-z0-9_/-]+\z}
        && $value->{nfs_source} !~ m{(?:/\.|//)};
    return $value;
}

sub mount_contract {
    my ($text, $point, $source) = @_;
    my @matches;
    for my $line (split /\n/, $text) {
        my ($before, $after) = split / - /, $line, 2;
        reject() unless defined($after);
        my @left = split / /, $before;
        my @right = split / /, $after;
        reject() unless @left >= 6 && @right >= 3;
        my $path = $left[4];
        $path =~ s/\\([0-7]{3})/chr(oct($1))/ge;
        reject() if index($path, $point . '/') == 0;
        next unless $path eq $point;
        push @matches, 1;
        reject() unless ($right[0] eq 'nfs4' || $right[0] eq 'nfs') && $right[1] eq $source
            && $left[3] eq '/';
        my %options = map { $_ => 1 } split /,/, $left[5] . ',' . $right[2];
        my @versions = grep { /\A(?:nfsvers|vers)=/ } keys %options;
        reject() unless @versions == 1;
        reject() unless ($options{'vers=4.1'} || $options{'nfsvers=4.1'})
            && $options{hard} && $options{'local_lock=none'} && $options{rw} && !$options{ro};
        reject() if grep { $options{$_} } qw(soft softerr softreval nolock local_lock=all local_lock=flock local_lock=posix);
    }
    reject() unless @matches == 1;
}

sub control_identity {
    my ($text, $identifier) = @_;
    my @ids = $text =~ /^Database system identifier:\s*(\d+)\s*$/mg;
    my @states = $text =~ /^Database cluster state:\s*([^\n]+)$/mg;
    reject() unless @ids == 1 && $ids[0] eq $identifier && @states == 1 && $states[0] eq 'shut down';
}

sub version_identity {
    my ($text) = @_;
    reject() unless $text =~ /\Apostgres \(PostgreSQL\) 18(?:[.][0-9]+)*(?:[ \t][^\r\n]*)?\r?\n?\z/;
}

sub capture {
    my ($program, @args) = @_;
    my $pid = open(my $pipe, '-|');
    reject() unless defined($pid);
    if ($pid == 0) {
        open(STDIN, '<', '/dev/null') or POSIX::_exit(125);
        open(STDERR, '>', '/dev/null') or POSIX::_exit(125);
        exec($program, @args) or POSIX::_exit(125);
    }
    local $/;
    my $output = <$pipe>;
    close($pipe) or reject();
    reject() unless defined($output) && length($output) <= 16384;
    return $output;
}

sub control {
    my ($data, $identifier) = @_;
    local $ENV{LC_ALL} = 'C';
    control_identity(capture('/usr/lib/postgresql/18/bin/pg_controldata', $data), $identifier);
}

sub acquire_lock {
    my ($path, $uid, $gid, $device) = @_;
    my @before = private_path($path, 'file', 0600, $uid, $gid, $device);
    sysopen(my $file, $path, O_RDWR | O_NOFOLLOW) or reject();
    my @opened = stat($file);
    reject() unless $opened[0] == $before[0] && $opened[1] == $before[1];
    # Proven with the pinned Linux amd64 PostgreSQL image; never substitute flock(2).
    # Perl writes the fcntl result back into its third argument.
    my $record = pack('ssxxxxqqixxxx', F_WRLCK, SEEK_SET, 0, 0, 0);
    reject() unless $^O eq 'linux' && (uname())[4] eq 'x86_64' && length($record) == 32;
    fcntl($file, F_SETLK, $record) or reject();
    return $file;
}

sub postgres_command {
    my ($data) = @_;
    return ('/usr/lib/postgresql/18/bin/postgres', '-D', $data,
            '-c', "data_directory=$data", '-c', "config_file=$data/postgresql.conf",
            '-c', "hba_file=$data/pg_hba.conf", '-c', "ident_file=$data/pg_ident.conf",
            '-c', 'fsync=on', '-c', 'synchronous_commit=on', '-c', 'full_page_writes=on',
            '-c', 'logging_collector=off', '-c', 'log_destination=stderr',
            '-c', 'listen_addresses=*', '-c', 'unix_socket_directories=/var/run/postgresql',
            '-c', 'unix_socket_permissions=0700');
}

sub run_writer {
    reject() if @ARGV;
    reject() unless $< == 65534 && $( == 65534;
    umask 0077;
    version_identity(capture('/usr/lib/postgresql/18/bin/postgres', '--version'));
    my $root = '/var/lib/postgresql';
    my $private = "$root/.kagent-qnap";
    my $data = "$root/18/docker";
    my $contract = approval(read_small('/var/run/kagent-qnap-approval/contract.json'));
    mount_contract(read_small('/proc/self/mountinfo', 1048576), $root, $contract->{nfs_source});
    # Provisioner/export permissions need not be private; only the seeded children are.
    my @root = private_path($root, 'dir', undef, 65534, 65534, undef);
    for my $path ($private, "$root/18", $data, "$data/global", "$data/pg_wal", "$data/pg_tblspc") {
        private_path($path, 'dir', 0700, 65534, 65534, $root[0]);
    }
    for my $path ("$private/approved.json", "$data/PG_VERSION", "$data/global/pg_control",
                  "$data/postgresql.conf", "$data/pg_hba.conf", "$data/pg_ident.conf") {
        private_path($path, 'file', 0600, 65534, 65534, $root[0]);
    }
    my $marker = approval(read_small("$private/approved.json"));
    reject() unless JSON::PP->new->canonical->encode($marker) eq JSON::PP->new->canonical->encode($contract);
    reject() unless read_small("$data/PG_VERSION") eq "18\n";
    opendir(my $tablespaces, "$data/pg_tblspc") or reject();
    my @tablespaces = grep { $_ ne '.' && $_ ne '..' } readdir($tablespaces);
    closedir($tablespaces) or reject();
    reject() if @tablespaces;
    for my $name (qw(postmaster.pid standby.signal recovery.signal backup_label tablespace_map)) {
        require_absent("$data/$name");
    }
    my $lock = acquire_lock("$private/writer.lock", 65534, 65534, $root[0]);
    # The old holder may have released between the checks above and F_SETLK.
    require_absent("$private/active.json");
    require_absent("$data/postmaster.pid");
    control($data, $contract->{system_identifier});
    my $pod_uid = read_small('/var/run/kagent-pod/uid');
    reject() unless $pod_uid =~ /\A[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\z/;
    sysopen(my $active, "$private/active.json", O_RDWR | O_CREAT | O_EXCL | O_NOFOLLOW, 0600) or reject();
    print {$active} JSON::PP->new->canonical->encode({pod_uid => $pod_uid, approval_id => $contract->{approval_id}, fence_id => $contract->{fence_id}}) or reject();
    $active->sync or reject();
    # A durable breadcrumb remains after supervisor SIGKILL, node loss or failed startup.
    open(my $directory, '<', $private) or reject();
    $directory->sync or reject();
    close($directory) or reject();
    my ($child, $stopping);
    local $SIG{TERM} = sub { $stopping = 1; kill 'INT', $child if defined $child; };
    local $SIG{INT} = sub { $stopping = 1; kill 'INT', $child if defined $child; };
    $child = fork();
    reject() unless defined $child;
    if ($child == 0) {
        $SIG{TERM} = $SIG{INT} = 'DEFAULT';
        open(STDIN, '<', '/dev/null') or POSIX::_exit(125);
        open(STDOUT, '>', '/dev/null') or POSIX::_exit(125);
        open(STDERR, '>', '/dev/null') or POSIX::_exit(125);
        my @command = postgres_command($data);
        exec {$command[0]} @command or POSIX::_exit(125);
    }
    kill 'INT', $child if $stopping;
    my $status;
    while (1) {
        my $result = waitpid($child, 0);
        next if $result == -1 && $! == EINTR;
        reject() if $result != $child;
        $status = $?;
        last;
    }
    reject() unless $status == 0;
    control($data, $contract->{system_identifier});
    require_absent("$data/postmaster.pid");
    my @ours = stat($active);
    my @current = private_path("$private/active.json", 'file', 0600, 65534, 65534, $root[0]);
    reject() unless $ours[0] == $current[0] && $ours[1] == $current[1];
    unlink("$private/active.json") or reject();
    open(my $finished, '<', $private) or reject();
    $finished->sync or reject();
    close($finished) or reject();
    close($active) or reject();
    close($lock) or reject();
}

unless (caller) {
    eval { run_writer(); 1 } or do { print STDERR "Kagent QNAP writer blocked; inspect the private recovery record.\n"; exit 125; };
}
1;
