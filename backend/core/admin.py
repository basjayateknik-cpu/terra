from django.contrib import admin
from .models import Employee,Competency,Standard,Material,Course,Enrollment,Assessment,CompetencyRecord,DevelopmentPlan,HSEObservation,KPIEntry,WorkOrder,AuditLog,AssignmentHistory
for model in [Employee,Competency,Standard,Material,Course,Enrollment,Assessment,CompetencyRecord,DevelopmentPlan,HSEObservation,KPIEntry,WorkOrder,AuditLog,AssignmentHistory]: admin.site.register(model)
