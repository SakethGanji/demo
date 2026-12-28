(function (w) {
  var part = ["HBRDEMO", "KEY", "0000", "NOTREAL"];
  w.HARBOR_CONFIG = {
    apiBase: "/harbor/api",
    rateBase: "/ratesvc/v1",
    healthUrl: "/harbor/health",
    tokenHeader: "X-Harbor-Token",
    analyticsId: "HBR-AN-0000-00",
    mapsKey: part.join("_"),
    idleTimeoutMs: 900000,
    singleTxnLimitCents: 2500000,
    release: "web-3.4.2"
  };
})(window);
