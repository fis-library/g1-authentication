"""Rutas bajo /api/v1/authentication/ (conventions.md §2)."""

from django.urls import path

from accounts import views

urlpatterns = [
    # Sesión
    path("register", views.RegisterView.as_view(), name="register"),
    path("login", views.LoginView.as_view(), name="login"),
    path("refresh", views.RefreshView.as_view(), name="refresh"),
    path("logout", views.LogoutView.as_view(), name="logout"),
    path("logout-all", views.LogoutAllView.as_view(), name="logout-all"),
    # Perfil
    path("users", views.UsersView.as_view(), name="users"),
    path("users/me", views.MeView.as_view(), name="me"),
    path("users/me/subscription", views.SubscriptionView.as_view(), name="subscription"),
    path("users/me/pricing-token", views.PricingTokenView.as_view(), name="pricing-token"),
    path("users/<str:userId>", views.UserDetailView.as_view(), name="user-detail"),
    # Planes
    path("pricing", views.PricingView.as_view(), name="pricing"),
]
