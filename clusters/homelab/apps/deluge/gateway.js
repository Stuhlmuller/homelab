Ext.onReady(function () {
    deluge.login.on('beforeshow', function () {
        window.location.replace('/oauth2/logout');
        return false;
    });
});
