from django.urls import path
from . import views

urlpatterns = [
    path('', views.core, name='home'),
    path('audit_upload', views.audit_upload, name='audit_upload'),
    path('audits_list', views.audits_list, name='audits_list'),
    path("audits/<str:audit_id>/", views.audit_detail, name="audit_detail"),
    path("audits/<str:audit_id>/evaluate/", views.audit_evaluate, name="audit_evaluate"),
    path("audits/<str:audit_id>/generate_offers/", views.offer_generation_view, name="generate_offers"),
]