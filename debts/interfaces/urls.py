from django.urls import path

from .views import DebtConsultationView

urlpatterns = [
    path("v1/debitos/consulta", DebtConsultationView.as_view(), name="debitos-consulta"),
]
