from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator, MaxValueValidator

class Employee(models.Model):
    ROLES=[(x,x) for x in ['admin','hr','manager','assessor','employee']]
    user=models.OneToOneField(User,on_delete=models.CASCADE,related_name='employee')
    nik=models.CharField(max_length=40,unique=True)
    name=models.CharField(max_length=150)
    position=models.CharField(max_length=100,default='Teknisi')
    field=models.CharField(max_length=100,default='HVAC')
    site=models.CharField(max_length=150,default='Gedung A')
    role=models.CharField(max_length=20,choices=ROLES,default='employee')
    manager=models.ForeignKey('self',null=True,blank=True,on_delete=models.SET_NULL,related_name='team')
    active=models.BooleanField(default=True)
    def __str__(self): return self.name

class AssignmentHistory(models.Model):
    employee=models.ForeignKey(Employee,on_delete=models.CASCADE)
    data=models.JSONField()
    changed_by=models.ForeignKey(User,null=True,on_delete=models.SET_NULL)
    changed_at=models.DateTimeField(auto_now_add=True)

class Competency(models.Model):
    code=models.CharField(max_length=16,unique=True)
    name=models.CharField(max_length=250)
    domain=models.CharField(max_length=60)
    description=models.TextField(blank=True)
    keywords=models.JSONField(default=list)
    def __str__(self): return f'{self.code} · {self.name}'

class Standard(models.Model):
    competency=models.ForeignKey(Competency,on_delete=models.CASCADE)
    position=models.CharField(max_length=100)
    level=models.PositiveSmallIntegerField(validators=[MinValueValidator(0),MaxValueValidator(4)])
    class Meta: constraints=[models.UniqueConstraint(fields=['competency','position'],name='unique_standard')]

class Material(models.Model):
    title=models.CharField(max_length=250)
    file=models.FileField(upload_to='materials/%Y/%m/',blank=True)
    source_url=models.URLField(blank=True)
    notes=models.TextField(blank=True)
    text=models.TextField(blank=True)
    status=models.CharField(max_length=20,default='draft')
    extraction_status=models.CharField(max_length=30,default='pending')
    extraction_note=models.TextField(blank=True)
    created_by=models.ForeignKey(User,on_delete=models.PROTECT,related_name='materials')
    reviewed_by=models.ForeignKey(User,null=True,blank=True,on_delete=models.SET_NULL,related_name='reviewed_materials')
    created_at=models.DateTimeField(auto_now_add=True)
    competencies=models.ManyToManyField(Competency,through='MaterialMapping')

class MaterialMapping(models.Model):
    material=models.ForeignKey(Material,on_delete=models.CASCADE,related_name='mappings')
    competency=models.ForeignKey(Competency,on_delete=models.CASCADE)
    score=models.FloatField(default=0)
    evidence=models.TextField(blank=True)
    approved=models.BooleanField(default=False)
    class Meta: constraints=[models.UniqueConstraint(fields=['material','competency'],name='unique_material_mapping')]

class Course(models.Model):
    title=models.CharField(max_length=250)
    category=models.CharField(max_length=100,default='Teknis')
    description=models.TextField(blank=True)
    status=models.CharField(max_length=20,default='draft')
    duration_minutes=models.PositiveIntegerField(default=30)
    pass_score=models.PositiveSmallIntegerField(default=70,validators=[MinValueValidator(0),MaxValueValidator(100)])
    materials=models.ManyToManyField(Material,blank=True)
    competencies=models.ManyToManyField(Competency,blank=True)
    lessons=models.JSONField(default=list)
    quiz=models.JSONField(default=list)
    created_by=models.ForeignKey(User,on_delete=models.PROTECT)

class Enrollment(models.Model):
    employee=models.ForeignKey(Employee,on_delete=models.CASCADE)
    course=models.ForeignKey(Course,on_delete=models.CASCADE)
    due_date=models.DateField(null=True,blank=True)
    completed_lessons=models.JSONField(default=list)
    quiz_score=models.FloatField(null=True,blank=True)
    completed_at=models.DateTimeField(null=True,blank=True)
    class Meta: constraints=[models.UniqueConstraint(fields=['employee','course'],name='unique_enrollment')]

class QuizAttempt(models.Model):
    enrollment=models.ForeignKey(Enrollment,on_delete=models.CASCADE)
    score=models.FloatField()
    answers=models.JSONField()
    created_at=models.DateTimeField(auto_now_add=True)

class Assessment(models.Model):
    employee=models.ForeignKey(Employee,on_delete=models.CASCADE)
    competency=models.ForeignKey(Competency,on_delete=models.CASCADE)
    assessor=models.ForeignKey(User,on_delete=models.PROTECT,related_name='assessments')
    scheduled_date=models.DateField(null=True,blank=True)
    evidence=models.TextField(blank=True)
    evidence_file=models.FileField(upload_to='evidence/%Y/%m/',blank=True)
    rubric=models.JSONField(default=dict)
    level=models.PositiveSmallIntegerField(null=True,blank=True,validators=[MinValueValidator(1),MaxValueValidator(4)])
    status=models.CharField(max_length=20,default='scheduled')
    notes=models.TextField(blank=True)
    approved_at=models.DateTimeField(null=True,blank=True)

class CompetencyRecord(models.Model):
    employee=models.ForeignKey(Employee,on_delete=models.CASCADE)
    competency=models.ForeignKey(Competency,on_delete=models.CASCADE)
    assessment=models.ForeignKey(Assessment,on_delete=models.PROTECT)
    level=models.PositiveSmallIntegerField()
    valid_until=models.DateField()
    class Meta: constraints=[models.UniqueConstraint(fields=['employee','competency'],name='unique_record')]

class DevelopmentPlan(models.Model):
    employee=models.ForeignKey(Employee,on_delete=models.CASCADE)
    competency=models.ForeignKey(Competency,on_delete=models.CASCADE)
    course=models.ForeignKey(Course,null=True,blank=True,on_delete=models.SET_NULL)
    mentor=models.ForeignKey(Employee,null=True,blank=True,on_delete=models.SET_NULL,related_name='mentoring')
    goal=models.TextField()
    due_date=models.DateField(null=True,blank=True)
    status=models.CharField(max_length=20,default='proposed')

class HSEObservation(models.Model):
    employee=models.ForeignKey(Employee,on_delete=models.CASCADE)
    period=models.CharField(max_length=7)
    criterion=models.CharField(max_length=250)
    compliant=models.PositiveIntegerField(default=0)
    eligible=models.PositiveIntegerField(default=0)
    critical_open=models.BooleanField(default=False)
    evidence=models.TextField()
    status=models.CharField(max_length=20,default='draft')
    validated_by=models.ForeignKey(User,null=True,on_delete=models.SET_NULL)

class KPIEntry(models.Model):
    employee=models.ForeignKey(Employee,on_delete=models.CASCADE)
    period=models.CharField(max_length=7)
    indicator=models.CharField(max_length=250)
    numerator=models.FloatField(null=True,blank=True)
    denominator=models.FloatField(null=True,blank=True)
    target=models.FloatField(default=.95)
    source=models.CharField(max_length=80,default='Manual terverifikasi')
    evidence=models.TextField(blank=True)
    status=models.CharField(max_length=20,default='draft')

class AttendanceSummary(models.Model):
    employee=models.ForeignKey(Employee,on_delete=models.CASCADE,related_name='attendance_records')
    period=models.CharField(max_length=7)
    working_days=models.PositiveIntegerField(default=22)
    present_days=models.PositiveIntegerField(default=0)
    late_days=models.PositiveIntegerField(default=0)
    leave_days=models.PositiveIntegerField(default=0)
    sick_days=models.PositiveIntegerField(default=0)
    absent_days=models.PositiveIntegerField(default=0)
    source=models.CharField(max_length=80,default='Input manual')
    notes=models.TextField(blank=True)
    updated_by=models.ForeignKey(User,null=True,blank=True,on_delete=models.SET_NULL)
    updated_at=models.DateTimeField(auto_now=True)
    class Meta:
        constraints=[models.UniqueConstraint(fields=['employee','period'],name='unique_attendance_period')]

class WorkOrder(models.Model):
    source_system=models.CharField(max_length=80)
    external_id=models.CharField(max_length=100)
    employee=models.ForeignKey(Employee,on_delete=models.PROTECT)
    employees=models.ManyToManyField(Employee,blank=True,related_name='workorders')
    site=models.CharField(max_length=150)
    asset=models.CharField(max_length=150,blank=True)
    title=models.CharField(max_length=250)
    status=models.CharField(max_length=60)
    due_date=models.DateField(null=True,blank=True)
    accepted_date=models.DateField(null=True,blank=True)
    updated_at=models.DateTimeField(auto_now=True)
    class Meta: constraints=[models.UniqueConstraint(fields=['source_system','external_id'],name='unique_workorder')]

class AuditLog(models.Model):
    actor=models.ForeignKey(User,null=True,on_delete=models.SET_NULL)
    action=models.CharField(max_length=120)
    object_type=models.CharField(max_length=60)
    object_id=models.CharField(max_length=60,blank=True)
    detail=models.JSONField(default=dict)
    created_at=models.DateTimeField(auto_now_add=True)

class AISetting(models.Model):
    provider=models.CharField(max_length=50,default='sumopod')
    base_url=models.URLField(default='https://ai.sumopod.com/v1')
    model=models.CharField(max_length=100,default='gpt-6-luna')
    api_key=models.CharField(max_length=300,blank=True,default='')
    youtube_api_key=models.CharField(max_length=300,blank=True,default='')
    gemini_api_key=models.CharField(max_length=300,blank=True,default='')
    gemini_model=models.CharField(max_length=100,blank=True,default='gemini-2.5-flash')
    enabled=models.BooleanField(default=True)
    updated_by=models.ForeignKey(User,null=True,blank=True,on_delete=models.SET_NULL)
    updated_at=models.DateTimeField(auto_now=True)

class CMMSSetting(models.Model):
    source_system=models.CharField(max_length=80,default='CMMS')
    endpoint_url=models.URLField(blank=True,default='')
    employees_endpoint_url=models.URLField(blank=True,default='')
    auth_type=models.CharField(max_length=20,default='bearer')
    api_token=models.CharField(max_length=300,blank=True,default='')
    strict_site=models.BooleanField(default=True)
    enabled=models.BooleanField(default=True)
    last_sync_at=models.DateTimeField(null=True,blank=True)
    last_sync_status=models.CharField(max_length=300,blank=True,default='')
    updated_by=models.ForeignKey(User,null=True,blank=True,on_delete=models.SET_NULL)
    updated_at=models.DateTimeField(auto_now=True)

class AttendanceAPISetting(models.Model):
    source_system=models.CharField(max_length=80,default='CMMS Absensi')
    endpoint_url=models.URLField(blank=True,default='')
    auth_type=models.CharField(max_length=20,default='bearer')
    api_token=models.CharField(max_length=300,blank=True,default='')
    enabled=models.BooleanField(default=True)
    last_sync_at=models.DateTimeField(null=True,blank=True)
    last_sync_status=models.CharField(max_length=300,blank=True,default='')
    updated_by=models.ForeignKey(User,null=True,blank=True,on_delete=models.SET_NULL)
    updated_at=models.DateTimeField(auto_now=True)
