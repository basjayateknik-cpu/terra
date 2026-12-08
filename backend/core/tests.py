import io,datetime
from unittest.mock import patch
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client,override_settings
from django.utils import timezone
from rest_framework.test import APITestCase
from .models import *

@override_settings(CELERY_TASK_ALWAYS_EAGER=True)
class TeraBusinessTests(APITestCase):
    def setUp(self):
        def employee(username,role,manager=None,site='Gedung A'):
            user=User.objects.create_user(username=username,password='Test-Password-2026!')
            return Employee.objects.create(user=user,nik=username,name=username,role=role,manager=manager,site=site)
        self.admin=employee('admin','admin');self.manager=employee('manager','manager');self.assessor=employee('assessor','assessor');self.worker=employee('worker','employee',self.manager);self.other=employee('other','employee',site='Gedung B')
        self.comp=Competency.objects.create(code='T04',name='Operasi HVAC chiller',domain='Teknis',keywords=['chiller','hvac','evaporator'])
        self.course=Course.objects.create(title='Kelas uji',status='published',created_by=self.admin.user,lessons=[{'id':'1','title':'Dasar','body':'Materi'}],quiz=[{'id':'q1','question':'Pilih bukti','options':['Tanpa bukti','Bukti praktik'],'answer':1}])
        self.enroll=Enrollment.objects.create(employee=self.worker,course=self.course)
    def as_user(self,emp): self.client.force_authenticate(emp.user)
    def assessment(self): return Assessment.objects.create(employee=self.worker,competency=self.comp,assessor=self.assessor.user)
    def test_anonymous_denied(self): self.assertEqual(self.client.get('/api/employees/').status_code,403)
    def test_employee_scope_cannot_read_other(self):
        self.as_user(self.worker)
        self.assertEqual([r['id'] for r in self.client.get('/api/employees/').data],[self.worker.id])
        self.assertEqual(self.client.get(f'/api/employees/{self.other.id}/').status_code,404)
    def test_employee_cannot_escalate_role(self):
        self.as_user(self.worker)
        self.assertEqual(self.client.patch(f'/api/employees/{self.worker.id}/',{'role':'admin'}).status_code,403)
    def test_manager_cannot_assign_outside_team(self):
        self.as_user(self.manager)
        r=self.client.post('/api/enrollments/',{'employee':self.other.id,'course':self.course.id})
        self.assertEqual(r.status_code,403)
    def test_quiz_answers_not_exposed(self):
        self.as_user(self.worker);r=self.client.get('/api/courses/').data[0]
        self.assertNotIn('quiz',r);self.assertNotIn('answer',r['quiz_questions'][0])
    def test_quiz_completion_does_not_create_competency(self):
        self.as_user(self.worker)
        self.client.post(f'/api/enrollments/{self.enroll.id}/lesson/',{'lesson_id':'1'})
        r=self.client.post(f'/api/enrollments/{self.enroll.id}/quiz/',{'answers':{'q1':1}},format='json')
        self.assertEqual(r.status_code,200);self.enroll.refresh_from_db()
        self.assertIsNotNone(self.enroll.completed_at);self.assertEqual(CompetencyRecord.objects.count(),0)
    def test_cannot_mark_nonexistent_lesson(self):
        self.as_user(self.worker)
        self.assertEqual(self.client.post(f'/api/enrollments/{self.enroll.id}/lesson/',{'lesson_id':'fake'}).status_code,400)
    def test_manager_cannot_complete_employee_learning(self):
        self.as_user(self.manager)
        self.assertEqual(self.client.post(f'/api/enrollments/{self.enroll.id}/lesson/',{'lesson_id':'1'}).status_code,403)
    def test_approved_assessment_creates_record(self):
        a=self.assessment();self.as_user(self.worker)
        self.assertEqual(self.client.post(f'/api/assessments/{a.id}/evidence/',{'evidence':'WO-001, hasil observasi praktik'}).status_code,200)
        self.as_user(self.assessor)
        r=self.client.post(f'/api/assessments/{a.id}/approve/',{'rubric':{'knowledge':4,'practice':3,'safety':3},'notes':'Rubrik diamati langsung dan bukti sesuai.'},format='json')
        self.assertEqual(r.status_code,200);self.assertEqual(CompetencyRecord.objects.get().level,3)
    def test_assessment_requires_designated_assessor_and_evidence(self):
        a=self.assessment();self.as_user(self.admin)
        self.assertEqual(self.client.post(f'/api/assessments/{a.id}/approve/',{},format='json').status_code,403)
        self.as_user(self.assessor)
        self.assertEqual(self.client.post(f'/api/assessments/{a.id}/approve/',{},format='json').status_code,400)
    def test_cannot_schedule_self_assessment(self):
        self.as_user(self.admin)
        r=self.client.post('/api/assessments/',{'employee':self.admin.id,'competency':self.comp.id,'assessor':self.admin.user.id})
        self.assertEqual(r.status_code,400)
    def test_upload_maps_text_but_requires_review(self):
        self.as_user(self.admin)
        f=SimpleUploadedFile('materi.txt',b'Pemeriksaan chiller HVAC dan evaporator. Catat kondisi chiller.')
        r=self.client.post('/api/materials/',{'title':'Materi HVAC','file':f},format='multipart')
        self.assertEqual(r.status_code,201)
        obj=Material.objects.get(pk=r.data['id']);self.assertEqual(obj.status,'review');self.assertTrue(obj.mappings.exists());self.assertFalse(obj.mappings.filter(approved=True).exists())
        self.as_user(self.worker);self.assertEqual(self.client.get(f'/api/materials/{obj.id}/download/').status_code,404)
        self.as_user(self.admin)
        r=self.client.post(f'/api/materials/{obj.id}/review/',{'codes':['T04'],'note':'Isi mendukung pemeriksaan HVAC, sebagian kompetensi.'},format='json')
        self.assertEqual(r.status_code,200);obj.refresh_from_db();self.assertEqual(obj.status,'published')
    def test_invalid_pdf_rejected(self):
        self.as_user(self.admin)
        r=self.client.post('/api/materials/',{'title':'PDF palsu','file':SimpleUploadedFile('bad.pdf',b'not a pdf')},format='multipart')
        self.assertEqual(r.status_code,400)
    def test_cmms_import_is_idempotent_and_atomic(self):
        self.as_user(self.admin)
        header='source_system,external_id,nik,site,title,status\n'
        data=header+'cmms,001,worker,Gedung A,PM chiller,completed\n'
        for _ in range(2):
            r=self.client.post('/api/workorders/import_csv/',{'file':SimpleUploadedFile('wo.csv',data.encode())},format='multipart');self.assertEqual(r.status_code,200)
        self.assertEqual(WorkOrder.objects.count(),1)
        bad=header+'cmms,002,worker,Gedung A,PM,completed\ncmms,003,unknown,Gedung A,PM,new\n'
        r=self.client.post('/api/workorders/import_csv/',{'file':SimpleUploadedFile('wo.csv',bad.encode())},format='multipart')
        self.assertEqual(r.status_code,400);self.assertEqual(WorkOrder.objects.count(),1)
    def test_hse_critical_findings_block_validation(self):
        h=HSEObservation.objects.create(employee=self.worker,period='2026-11',criterion='Izin kerja',compliant=5,eligible=5,critical_open=True,evidence='Observasi 001')
        self.as_user(self.manager)
        self.assertEqual(self.client.post(f'/api/hse/{h.id}/validate_record/',{}).status_code,400)
        self.assertIsNone(self.client.get(f'/api/hse/{h.id}/').data['score'])
    def test_missing_kpi_is_not_zero(self):
        k=KPIEntry.objects.create(employee=self.worker,period='2026-11',indicator='PM',numerator=None,denominator=None)
        self.as_user(self.manager)
        self.assertIsNone(self.client.get(f'/api/kpis/{k.id}/').data['actual'])
        self.assertEqual(self.client.post(f'/api/kpis/{k.id}/validate_record/',{}).status_code,400)
    def test_csrf_required_for_login(self):
        client=Client(enforce_csrf_checks=True)
        self.assertEqual(client.post('/api/auth/login/',data='{"username":"worker","password":"Test-Password-2026!"}',content_type='application/json').status_code,403)
    def test_position_changes_are_audited(self):
        self.as_user(self.admin)
        self.assertEqual(self.client.patch(f'/api/employees/{self.worker.id}/',{'position':'Leader'},format='json').status_code,200)
        self.assertEqual(AssignmentHistory.objects.filter(employee=self.worker).count(),1)
    def test_published_enrolled_course_cannot_be_rewritten(self):
        self.as_user(self.admin)
        r=self.client.patch(f'/api/courses/{self.course.id}/',{'lessons':[{'id':'2','title':'Ganti','body':'Ganti'}]},format='json')
        self.assertEqual(r.status_code,400)
    def test_change_password_requires_old_password(self):
        self.as_user(self.worker)
        self.assertEqual(self.client.post('/api/auth/password/',{'old_password':'wrong','new_password':'New-Password-2026!'}).status_code,400)
        self.assertEqual(self.client.post('/api/auth/password/',{'old_password':'Test-Password-2026!','new_password':'New-Password-2026!'}).status_code,200)
        self.worker.user.refresh_from_db();self.assertTrue(self.worker.user.check_password('New-Password-2026!'))
    def test_empty_quiz_option_rejected(self):
        self.as_user(self.admin)
        r=self.client.post('/api/courses/',{'title':'Kuis invalid','status':'draft','quiz':[{'id':'1','question':'Q','options':['','Ada'],'answer':1}]},format='json')
        self.assertEqual(r.status_code,400)
    def test_ai_settings_admin_only_and_key_masked(self):
        self.as_user(self.worker)
        self.assertEqual(self.client.get('/api/ai-settings/').status_code,403)
        self.as_user(self.manager)
        self.assertEqual(self.client.patch('/api/ai-settings/',{'api_key':'sk-test-1234567890'},format='json').status_code,403)
        self.as_user(self.admin)
        r=self.client.patch('/api/ai-settings/',{'base_url':'https://ai.sumopod.com/v1','model':'gpt-6-luna','api_key':'sk-sumopod-secret-9876','enabled':True},format='json')
        self.assertEqual(r.status_code,200)
        self.assertTrue(r.data['has_api_key'])
        self.assertNotIn('sk-sumopod-secret-9876',str(r.data))
        self.assertEqual(r.data['model'],'gpt-6-luna')
    @patch('core.tasks.call_sumopod')
    def test_material_uses_sumopod_ai_when_configured(self,mock_ai):
        AISetting.objects.create(provider='sumopod',base_url='https://ai.sumopod.com/v1',model='gpt-6-luna',api_key='sk-test-key',enabled=True)
        mock_ai.return_value='{"summary":"Panduan pendingin gedung.","mappings":[{"code":"T04","score":92,"evidence":"Membahas perawatan chiller."}]}'
        self.as_user(self.admin)
        f=SimpleUploadedFile('panduan.txt',b'Dokumen teknis perawatan mesin pendingin gedung.')
        r=self.client.post('/api/materials/',{'title':'Panduan Mesin Pendingin','file':f},format='multipart')
        self.assertEqual(r.status_code,201)
        obj=Material.objects.get(pk=r.data['id'])
        self.assertEqual(obj.status,'review')
        self.assertIn('Sumopod (gpt-6-luna)',obj.extraction_note)
        mapping=obj.mappings.get(competency=self.comp)
        self.assertEqual(mapping.score,92)
        self.assertFalse(mapping.approved)
    def test_cmms_settings_admin_only_and_token_masked(self):
        self.as_user(self.worker)
        self.assertEqual(self.client.get('/api/cmms-settings/').status_code,403)
        self.as_user(self.manager)
        self.assertEqual(self.client.patch('/api/cmms-settings/',{'api_token':'tok-secret-12345'},format='json').status_code,403)
        self.as_user(self.admin)
        r=self.client.patch('/api/cmms-settings/',{'endpoint_url':'https://cmms.example.com/api/integrations/tera/work-orders','auth_type':'bearer','api_token':'tok-secret-12345','enabled':True},format='json')
        self.assertEqual(r.status_code,200)
        self.assertTrue(r.data['has_token'])
        self.assertNotIn('tok-secret-12345',str(r.data))
    @patch('core.cmms.fetch_cmms_page')
    def test_cmms_api_sync_idempotent_and_skips_invalid(self,mock_fetch):
        CMMSSetting.objects.create(source_system='CMMS',endpoint_url='https://cmms.example.com/api/integrations/tera/work-orders',auth_type='bearer',api_token='tok-secret',strict_site=True,enabled=True)
        mock_fetch.return_value={
            'source_system':'CMMS',
            'page':1,'limit':200,'total':3,
            'items':[
                {'external_id':'WO-2026-00142','nrp':'worker','site':'Gedung A','asset':'CH-01','title':'PM Chiller','status':'accepted','due_date':'2026-12-10','accepted_date':'2026-12-09','updated_at':'2026-12-09T14:20:00Z'},
                {'external_id':'WO-2026-00143','nrp':'unknown','site':'Gedung A','asset':'','title':'Unknown tech','status':'open'},
                {'external_id':'WO-2026-00144','nrp':'worker','site':'Gedung Z','asset':'','title':'Wrong site','status':'open'},
            ]
        }
        self.as_user(self.admin)
        r=self.client.post('/api/workorders/sync_api/',{},format='json')
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.data['created'],1)
        self.assertEqual(r.data['skipped'],2)
        self.assertEqual(WorkOrder.objects.count(),1)
        wo=WorkOrder.objects.get(external_id='WO-2026-00142')
        self.assertEqual(wo.status,'accepted')
        self.assertEqual(str(wo.accepted_date),'2026-12-09')
        r2=self.client.post('/api/workorders/sync_api/',{},format='json')
        self.assertEqual(r2.status_code,200)
        self.assertEqual(r2.data['created'],0)
        self.assertEqual(r2.data['updated'],1)
        self.assertIsNotNone(mock_fetch.call_args.kwargs.get('updated_since'))
    @patch('core.cmms.fetch_cmms_page')
    def test_cmms_employee_sync_creates_and_updates(self,mock_fetch):
        CMMSSetting.objects.create(source_system='CMMS',endpoint_url='https://cmms.example.com/api/integrations/tera/work-orders',auth_type='bearer',api_token='tok-secret',enabled=True)
        mock_fetch.return_value={
            'source_system':'CMMS',
            'page':1,'limit':200,'total':2,
            'items':[
                {'nrp':'50073','nama':'Budi Tek','site':'IFF KARAWANG'},
                {'nrp':'worker','nama':'Worker Renamed','site':'Gedung B'},
            ]
        }
        self.as_user(self.admin)
        r=self.client.post('/api/employees/sync_cmms/',{},format='json')
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.data['created'],1)
        self.assertEqual(r.data['updated'],1)
        self.assertEqual(r.data['endpoint_url'],'https://cmms.example.com/api/integrations/tera/employees')
        new_emp=Employee.objects.get(nik='50073')
        self.assertEqual(new_emp.name,'Budi Tek')
        self.assertEqual(new_emp.site,'IFF KARAWANG')
        self.worker.refresh_from_db()
        self.assertEqual(self.worker.site,'Gedung B')
        self.assertTrue(AssignmentHistory.objects.filter(employee=self.worker).exists())
    @patch('core.cmms.fetch_cmms_page')
    def test_cmms_api_sync_multi_technician_nrps(self,mock_fetch):
        CMMSSetting.objects.create(source_system='CMMS',endpoint_url='https://cmms.example.com/api/integrations/tera/work-orders',auth_type='bearer',api_token='tok-secret',strict_site=False,enabled=True)
        mock_fetch.return_value={
            'source_system':'CMMS',
            'page':1,'limit':200,'total':1,
            'items':[
                {'external_id':'WO-TEAM-01','nrp':'worker','nrps':['worker','other'],'site':'Gedung A','title':'Overhaul Chiller','status':'In Progress'}
            ]
        }
        self.as_user(self.admin)
        r=self.client.post('/api/workorders/sync_api/',{},format='json')
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.data['created'],1)
        wo=WorkOrder.objects.get(external_id='WO-TEAM-01')
        self.assertEqual(wo.employees.count(),2)
        self.as_user(self.other)
        list_res=self.client.get('/api/workorders/')
        self.assertEqual(list_res.status_code,200)
        self.assertEqual(len(list_res.data),1)
        self.assertEqual(set(list_res.data[0]['employee_ids']),{self.worker.id,self.other.id})
