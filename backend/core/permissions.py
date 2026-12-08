from django.db.models import Q
from rest_framework.exceptions import PermissionDenied
from .models import Employee

def profile(user):
    try: return user.employee
    except Employee.DoesNotExist: raise PermissionDenied('Profil karyawan belum disiapkan.')

def is_admin(user): return user.is_authenticated and (user.is_superuser or profile(user).role in ['admin','hr'])
def is_reviewer(user): return is_admin(user)
def employee_scope(user):
    p=profile(user)
    if is_admin(user): return Employee.objects.all()
    if p.role=='manager': return Employee.objects.filter(Q(pk=p.pk)|Q(manager=p))
    return Employee.objects.filter(pk=p.pk)

def require_admin(user):
    if not is_admin(user): raise PermissionDenied('Hanya HR atau administrator yang berwenang.')

def require_supervisor(user, employee):
    if not is_admin(user) and (profile(user).role!='manager' or employee.manager_id!=profile(user).id):
        raise PermissionDenied('Tindakan ini memerlukan atasan yang berwenang.')

def audit(user,action,obj,detail=None):
    from .models import AuditLog
    AuditLog.objects.create(actor=user,action=action,object_type=obj.__class__.__name__,object_id=str(obj.pk),detail=detail or {})
