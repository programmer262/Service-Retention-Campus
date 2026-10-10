"""
URL configuration for ServiceClientel project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib.auth import views as auth_views
from django.urls import path
from Tracker import views
from Tracker.admin import secure_admin_site

urlpatterns = [
    path('admin/', secure_admin_site.urls),
    path('', views.dashboard, name='dashboard'),
    path('cases/', views.reclamation_list, name='reclamation-list'),
    path('cases/new/', views.reclamation_create, name='reclamation-create'),
    path('cases/<int:pk>/', views.reclamation_detail, name='reclamation-detail'),
    path(
        'cases/<int:pk>/assign/',
        views.reclamation_assign_agent,
        name='reclamation-assign-agent',
    ),
    path('students/', views.student_list, name='student-list'),
    path('students/new/', views.student_create, name='student-create'),
    path('students/<int:pk>/edit/', views.student_update, name='student-update'),
    path('students/<int:pk>/delete/', views.student_delete, name='student-delete'),
    path('agents/', views.agent_list, name='agent-list'),
    path('notifications/', views.notification_list, name='notification-list'),
    path(
        'notifications/<int:pk>/read/',
        views.notification_mark_read,
        name='notification-mark-read',
    ),
    path(
        'accounts/login/',
        auth_views.LoginView.as_view(template_name='registration/login.html'),
        name='login',
    ),
    path(
        'accounts/logout/',
        auth_views.LogoutView.as_view(),
        name='logout',
    ),
]
