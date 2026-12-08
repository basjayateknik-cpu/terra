from django.contrib import admin
from django.urls import path,include
from rest_framework.routers import DefaultRouter
from core import views as v
router=DefaultRouter()
for name,view in [('employees',v.EmployeeViewSet),('competencies',v.CompetencyViewSet),('standards',v.StandardViewSet),('materials',v.MaterialViewSet),('courses',v.CourseViewSet),('enrollments',v.EnrollmentViewSet),('assessments',v.AssessmentViewSet),('records',v.RecordViewSet),('plans',v.PlanViewSet),('hse',v.HSEViewSet),('kpis',v.KPIViewSet),('workorders',v.WorkOrderViewSet),('audit',v.AuditViewSet)]: router.register(name,view,basename=name)
urlpatterns=[path('admin/',admin.site.urls),path('api/auth/csrf/',v.csrf),path('api/auth/login/',v.login_view),path('api/auth/logout/',v.logout_view),path('api/auth/me/',v.me),path('api/auth/password/',v.change_password),path('api/ai-settings/',v.ai_settings_view),path('api/ai-settings/test/',v.ai_settings_test),path('api/cmms-settings/',v.cmms_settings_view),path('api/cmms-settings/test/',v.cmms_settings_test),path('api/dashboard/',v.dashboard),path('api/reports/learning.csv',v.report_csv),path('api/',include(router.urls))]
