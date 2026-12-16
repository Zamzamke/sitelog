from django.urls import include, path
from rest_framework.authtoken.views import obtain_auth_token
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("sites", views.SiteViewSet, basename="site")
router.register("workers", views.WorkerViewSet, basename="worker")
router.register("materials", views.MaterialViewSet, basename="material")
router.register("material-budgets", views.MaterialBudgetViewSet, basename="material-budget")
router.register("reports", views.ReportViewSet, basename="report")
router.register("issues", views.IssueViewSet, basename="issue")
router.register("alerts", views.AlertViewSet, basename="alert")
router.register("summaries", views.DailySummaryViewSet, basename="summary")

urlpatterns = [
    path("auth/token/", obtain_auth_token, name="api-token"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("ask/", views.ask, name="ask"),
    path("", include(router.urls)),
]
