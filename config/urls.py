from django.contrib import admin
from django.contrib.auth.views import LogoutView
from django.urls import path

from court import api, views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", views.home, name="home"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("cabinet/", views.dashboard, name="dashboard"),
    path("candidates/<int:pk>/", views.review, name="review"),
    path("candidates/<int:pk>/enroll/", views.accept, name="accept"),
    path("api/me/", api.profile),
    path("api/trial/", api.trial),
    path("api/candidates/", api.candidates),
    path("api/candidates/<int:pk>/", api.candidates),
    path("api/candidates/<int:pk>/enroll/", api.enrollment),
]
