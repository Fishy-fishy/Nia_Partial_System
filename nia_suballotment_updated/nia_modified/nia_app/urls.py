from django.urls import path
from . import views

urlpatterns = [
    # Sub-Allotment Advice
    path('', views.dashboard, name='dashboard'),
    path('index/',                       views.index,           name='index'),
    path('new/',                   views.create_advice,   name='create_advice'),
    path('<int:pk>/',              views.detail_advice,   name='detail_advice'),
    path('<int:pk>/edit/',         views.edit_advice,     name='edit_advice'),
    path('<int:pk>/delete/',       views.delete_advice,   name='delete_advice'),

    # Allotment Statement
    path('allotment/',                   views.allotment_list,    name='allotment_list'),
    path('allotment/new/',               views.allotment_create,  name='allotment_create'),
    path('allotment/<int:pk>/edit/',     views.allotment_edit,    name='allotment_edit'),
    path('allotment/<int:pk>/delete/',   views.allotment_delete,  name='allotment_delete'),
    path('asa-vs-ada/',            views.asa_vs_ada,      name='asa_vs_ada'),

    # Master Lists Management
    path('master-lists/', views.master_lists, name='master_lists'),

    # Master Table APIs
    path('api/gaa/',              views.api_get_gaa,           name='api_gaa'), 
    path('api/object-codes/',     views.api_get_object_codes,  name='api_object_codes'),
    path('api/descriptions/',     views.api_get_descriptions,  name='api_descriptions'),
    path('api/advice-numbers/',   views.api_get_advice_numbers,name='api_advice_numbers'),
    path('api/cis/',              views.api_get_cis,           name='api_cis'),
    path('api/save/',             views.api_save_item,         name='api_save'),
    path('api/delete/',           views.api_delete_item,       name='api_delete'),
    path('api/suballotment-records/', views.api_get_suballotment_records, name='api_suballotment_records'),
    path('search-suggestions/', views.search_suggestions, name='search_suggestions'),
    path('province/<str:office>/<str:province>/', views.province_table, name='province_table'),
    path('province/save/', views.save_province_table, name='save_province_table'),

    
    path('asa-search/', views.asa_search, name='asa_search'),
    path('cis-by-advice/', views.cis_by_advice, name='cis_by_advice'),
    # ADA Received
    path('ada-received/',                   views.ada_received_list,    name='ada_received_list'),
    path('ada-received/new/',               views.ada_received_create,  name='ada_received_create'),
    path('ada-received/<int:pk>/edit/',     views.ada_received_edit,    name='ada_received_edit'),
    path('ada-received/<int:pk>/delete/',   views.ada_received_delete,  name='ada_received_delete'),
    path("register/", views.register_view, name="register"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("dashboard/", views.user_dashboard, name="user_dashboard"),
    path("admin-dashboard/", views.admin_dashboard, name="admin_dashboard"),
    path("dashboard/users/<int:user_id>/change-password/", views.admin_change_password, name="admin_change_password"),
    path("dashboard/users/<int:user_id>/delete/", views.admin_delete_user, name="admin_delete_user"),
    path("dashboard/change-password/", views.change_own_password, name="change_own_password"),
    path("dashboard/delete-account/", views.delete_own_account, name="delete_own_account"),
    path("dashboard/users/<int:user_id>/approve/", views.approve_user, name="approve_user"),
    path("dashboard/users/<int:user_id>/reject/", views.reject_user, name="reject_user"),
    path("api/registration-status/", views.registration_status, name="registration_status"),
    
    
]
