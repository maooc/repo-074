from django.urls import path, include
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register(r'invoices', views.InvoiceViewSet, basename='invoice')
router.register(r'archive-folders', views.ArchiveFolderViewSet, basename='archive-folder')
router.register(r'access-logs', views.AccessLogViewSet, basename='access-log')

urlpatterns = [
    path('login/', views.LoginView.as_view(), name='login'),
    path('me/', views.CurrentUserView.as_view(), name='current-user'),
    path('invoices/upload/', views.InvoiceUploadView.as_view(), name='invoice-upload'),
    path('verification/submit/', views.VerificationSubmitView.as_view(), name='verification-submit'),
    path('verification/result/<int:task_id>/', views.VerificationResultView.as_view(), name='verification-result'),
    path('invoices/archive/', views.InvoiceArchiveView.as_view(), name='invoice-archive'),
    path('invoices/<int:invoice_id>/download/', views.InvoiceDownloadMockView.as_view(), name='invoice-download'),
    path('', include(router.urls)),
]
