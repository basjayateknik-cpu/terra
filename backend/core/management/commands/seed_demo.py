import json,secrets,datetime,getpass
from pathlib import Path
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.db import transaction
from django.utils import timezone
from core.models import *

KEYWORDS={'C01':['bahaya','hazard','risiko','unsafe','jha'],'C02':['loto','isolasi','energi','lockout','tagout','izin kerja'],'C03':['darurat','emergency','evakuasi','eskalasi'],'C06':['cmms','work order','wo','pencatatan','catatan'],'T02':['preventif','preventive','pemeliharaan','inspeksi'],'T03':['diagnosis','troubleshooting','gangguan'],'T04':['chiller','hvac','evaporator','kondensor','refrigerant','pendingin','ahu'],'T05':['elektrikal','listrik','panel','tegangan','arus'],'T06':['plumbing','pipa','pompa','drainase'],'T07':['kebakaran','hydrant','sprinkler','fire'],'T08':['bms','alarm','sensor','bas'],'T09':['akar masalah','rca','root cause'],'M05':['coaching','asesmen','mentor','kompetensi'],'L01':['stok','persediaan','stock opname'],'L02':['penerimaan','pengeluaran','material','gudang'],'L03':['spare part','suku cadang','part number'],'H01':['ergonomi','paparan','kesehatan'],'H02':['limbah','lingkungan','tumpahan'],'H03':['hse','audit','kepatuhan']}

class Command(BaseCommand):
    help='Memuat standar SOM dan akun demo. Tidak mengubah kata sandi akun yang sudah ada.'
    def add_arguments(self,p): p.add_argument('--password');p.add_argument('--no-demo',action='store_true')
    @transaction.atomic
    def handle(self,*args,**opts):
        password=opts['password'] or secrets.token_urlsafe(14)
        accounts=[('admin','Administrator TERA','ADM001','Chief','admin'),('manager','Budi Santoso','SOM001','Supervisor','manager'),('asesor','Dewi Lestari','SOM002','Senior teknisi','assessor'),('karyawan','Andi Pratama','SOM003','Teknisi','employee'),('hr','Pengelola HR','HR001','Admin engineering','hr')]
        if opts['no_demo']: accounts=[a for a in accounts if a[0] in ('admin','hr')]
        profiles={};created=[]
        for username,name,nik,position,role in accounts:
            u,new=User.objects.get_or_create(username=username,defaults={'is_staff':role=='admin','is_superuser':role=='admin'})
            if new: u.set_password(password);u.save();created.append(username)
            e,_=Employee.objects.get_or_create(user=u,defaults={'name':name,'nik':nik,'position':position,'role':role,'field':'HVAC','site':'Gedung A'})
            profiles[username]=e
        for username in ['asesor','karyawan'] if not opts['no_demo'] else []:
            if not profiles[username].manager_id: profiles[username].manager=profiles['manager'];profiles[username].save()
        admin=profiles['admin'].user
        data=json.loads((Path(__file__).resolve().parents[2]/'data/som_seed.json').read_text())
        for c in data['competencies']:
            obj,_=Competency.objects.get_or_create(code=c['code'],defaults={'name':c['name'],'domain':c['domain'],'keywords':KEYWORDS.get(c['code'],[])})
            for position,level in c['standards'].items(): Standard.objects.get_or_create(competency=obj,position=position,defaults={'level':level or 0})
        for c in data['catalog']:
            obj,_=Competency.objects.get_or_create(code=c['code'],defaults={'name':c['name'],'domain':'Tambahan katalog','keywords':KEYWORDS.get(c['code'],[])})
            material,_=Material.objects.get_or_create(title='Kandidat · '+c['title'],defaults={'source_url':c['url'] or '', 'notes':(c['scope'] or '')+'\nMateri internal: '+(c['internal'] or ''),'status':'draft','extraction_status':'candidate','extraction_note':'Kandidat dari katalog. Sumber belum diverifikasi ulang; belum tersedia sebagai kelas.','created_by':admin})
            MaterialMapping.objects.get_or_create(material=material,competency=obj,defaults={'evidence':'Pemetaan dari katalog rancangan, belum disahkan.'})
        if not opts['no_demo']:
            today=timezone.localdate();employee=profiles['karyawan']
            demos=[('Pemeliharaan Preventif Chiller','HVAC',['T02','T04']),('Izin Kerja dan Isolasi Energi','HSE',['C01','C02']),('Penggunaan CMMS','Operasional',['C06'])]
            for title,category,codes in demos:
                course,new=Course.objects.get_or_create(title=title,defaults={'category':category,'description':'Kelas demonstrasi alur TERA. Isi harus diganti dan disahkan pemilik kompetensi sebelum dipakai sebagai pelatihan operasional.','status':'published','created_by':admin,'lessons':[{'id':'1','title':'Tujuan dan batas pembelajaran','body':'Materi demonstrasi ini memperkenalkan alur belajar, pencatatan bukti, dan peninjauan hasil. Gunakan SOP resmi lokasi serta arahan atasan untuk pekerjaan nyata. Penyelesaian kelas tidak memberikan kewenangan kerja.'},{'id':'2','title':'Pengamatan dan pencatatan bukti','body':'Amati kondisi sesuai lingkup penugasan. Catat referensi aset, waktu, hasil pengamatan, dan kondisi yang perlu dieskalasikan. Jangan membuat kesimpulan kemampuan hanya dari selesainya satu pekerjaan.'},{'id':'3','title':'Tindak lanjut dan asesmen praktik','body':'Sampaikan bukti melalui halaman Asesmen Saya. Asesor yang ditunjuk meninjau pengetahuan, praktik, dan penerapan keselamatan. Hasil kuis merupakan bukti pengetahuan, sedangkan kompetensi ditetapkan melalui asesmen.'}],'quiz':[{'id':'q1','question':'Apakah penyelesaian kelas otomatis memberikan kewenangan kerja?','options':['Ya, tanpa pemeriksaan lain','Tidak, kewenangan dan asesmen dikelola terpisah'],'answer':1},{'id':'q2','question':'Apa yang diperlukan dalam peninjauan kompetensi?','options':['Bukti dan penilaian asesor','Hanya jumlah video yang ditonton'],'answer':0},{'id':'q3','question':'Bagaimana menangani kondisi di luar kewenangan?','options':['Mengabaikan kondisi tersebut','Mengikuti prosedur eskalasi lokasi'],'answer':1}]})
                course.competencies.add(*Competency.objects.filter(code__in=codes))
                enrollment,_=Enrollment.objects.get_or_create(employee=employee,course=course,defaults={'due_date':today+datetime.timedelta(days=7)})
                if new and title==demos[0][0]: enrollment.completed_lessons=['1'];enrollment.save()
            comp=Competency.objects.get(code='T04')
            Assessment.objects.get_or_create(employee=employee,competency=comp,assessor=profiles['asesor'].user,status='scheduled',defaults={'scheduled_date':today+datetime.timedelta(days=3),'notes':'Contoh jadwal. Rubrik dan masa tinjau masih perlu disahkan perusahaan.'})
            DevelopmentPlan.objects.get_or_create(employee=employee,competency=comp,goal='Demonstrasikan pemeriksaan sesuai SOP dan bukti pekerjaan yang dapat ditelusuri.',defaults={'due_date':today+datetime.timedelta(days=14)})
        self.stdout.write(self.style.SUCCESS(f'Standar SOM dan kandidat materi berhasil dimuat. Akun baru: {", ".join(created) or "tidak ada"}.'))
        if created: self.stdout.write('Kata sandi awal akun demo baru: '+password)
