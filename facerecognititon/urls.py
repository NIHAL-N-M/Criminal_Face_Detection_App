from django.conf.urls import url
from django.urls import path
from django.conf.urls.static import static
from django.conf import settings
from . import views
from .views import FileView


urlpatterns = [
    url(r'^$', views.index),
    url(r'^success$', views.success),

    url(r'^add_citizen$', views.addCitizen),
    url(r'^save_citizen$', views.saveCitizen),
    url(r'^view_citizens$', views.viewCitizens),
    path('edit_citizen/<int:citizen_id>/', views.editCitizen, name='edit_citizen'),
    path('delete_citizen/<int:citizen_id>/', views.deleteCitizen, name='delete_citizen'),

    path('wanted_citizen/<int:citizen_id>/', views.wantedCitizen, name='wanted_citizen'),
    path('free_citizen/<int:citizen_id>/', views.freeCitizen, name='free_citizen'),

    url(r'^add_user$', views.addUser),
    url(r'^save_user$', views.saveUser),
    url(r'^view_users$', views.viewUsers),
    path('delete_user/<int:user_id>/', views.deleteUser, name='delete_user'),

    url(r'^login$', views.login),
    url(r'^logout$', views.logOut),
    url(r'^detectImage$', views.detectImage),
    url(r'^detectVideo$', views.detectVideo),
    url(r'^detectWithWebcam$', views.detectWithWebcam),
    url(r'^live_surveillance$', views.liveSurveillance, name='live_surveillance'),
    url(r'^api/scan_frame$', views.scanWebcamFrame, name='scan_frame'),
    url(r'^upload$', FileView.as_view(), name='file-upload'),
    url(r'^clear_db$', views.clearDatabase),

    url(r'^spotted_criminals$', views.spottedCriminals),
    url(r'^api/detections_map$', views.detectionsMapApi, name='detections_map_api'),
    url(r'^export_detections$', views.exportDetections, name='export_detections'),
    path('found_thief/<int:thief_id>/', views.foundThief, name='found_thief'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
