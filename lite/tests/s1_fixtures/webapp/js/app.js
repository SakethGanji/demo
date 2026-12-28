angular.module('acme', []).config(['$routeProvider', function ($routeProvider) {
  $routeProvider
    .when('/home', { templateUrl: 'tpl/home.html', controller: 'HomeCtrl' })
    .when('/orders/:id', { templateUrl: 'tpl/order.html', controller: 'OrderCtrl' })
    .otherwise({ redirectTo: '/home' });
}]);
var AppRouter = Backbone.Router.extend({
  routes: { '': 'index', 'items/:id': 'showItem', 'search/:q/p:page': 'search', '*notFound': 'notFound' },
  index: function () {}, showItem: function (id) {}, search: function () {}, notFound: function () {}
});
function legacy() { if (location.hash === '#/legacy/report') { jQuery.ajax({ url: '/api/report' }); } }
