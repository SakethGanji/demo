/* Meridian admin console runtime configuration. Placeholder values only. */
window.MCS_CONFIG = (function () {
  var keyParts = ['MCSD', 'EMO-', 'NOT-', 'A-KE', 'Y-00'];
  var mapParts = ['demo', 'placeholder', 'only'];
  return {
    version: '1.9.2',
    apiBase: '/mcgate/api',
    adminApi: '/mcs-admin/api',
    feeEndpoint: 'http://fees.meridian.example:8080/FeeService',
    clientId: 'mcs-admin',
    apiKey: keyParts.join(''),
    mapsKey: mapParts.join('_'),
    defaultRoute: 'dashboard',
    pageSize: 25,
    riskWarnScore: 50,
    currencies: ['USD', 'EUR', 'GBP', 'JPY', 'CAD', 'AUD', 'CHF'],
    fxTiers: ['STD', 'PLUS', 'PREM'],
    feeModels: ['FLAT', 'ICPLUS']
  };
})();
