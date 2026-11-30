# NLP shadow → M0 rollback — W11/D54

Kapsam: HEH API'deki opt-in shadow'u kapatmak. Varsayılan zaten `rules`.
Bu belge komutları tarif eder; canlı deploy/rollback bu çalışma sırasında yapılmadı.

## Tetik ve hızlı kapatma

Timeout/worker/protokol hatası D53'te worker'ı kill eder ve shadow'u kapatır.
Tekrarlayan başarısız startup, artan busy oranı, beklenmeyen CPU/RAM veya API p95
ihlali durumunda önce kullanıcıya açık M0 yolunu koru. Hash uyuşmazlığını manifest
pin'ini değiştirerek aşma; bozuk artifact'i izole et.

Canlı uygulama içindeki server-owned kontrol:

```python
app.state.nlp_flags.disable()
app.state.nlp_metrics.flush(force=True)
```

Bu satırlar **çalışan API instance'ında** yürütülmelidir. Ayrı `python -c` process'i
mevcut servisi değiştirmez. Yönetim endpoint'i yoktur; güvenli mevcut runtime
erişimi yoksa kalıcı rules restart'ı kullan. Kill, çalışan worker'ı kapatır;
sonraki parse/health `rules`, model version null döndürür. Canlı flag geçicidir.

## Kalıcı rules başlangıcı

Servisin gerçek env kaynağında `HEH_NLP_MODE=rules` ayarla. Bundle'ın silinmesi veya
hash'inin değişmesi gerekmez; rules yolu model worker'ı oluşturmaz. Yerel örnek,
mevcut API'yi kendi çalıştırıcısından kontrollü durdurduktan sonra:

```powershell
Set-Location 'C:\Users\duran\Desktop\HEH\backend'
$env:HEH_NLP_MODE = 'rules'
uv run --frozen python -m heh_api
```

Staging `.env.staging` kaynağında da rules değerini kalıcı kaydet. Shell env'i
Compose env-file değerini geçersiz kılabileceğinden ikisini de kontrol et.
Yetkili operatör için, yalnız API'yi yeniden oluşturma örneği (deploy işlemi):

```powershell
Set-Location 'C:\Users\duran\Desktop\HEH'
$env:HEH_NLP_MODE = 'rules'
docker compose --env-file infrastructure/.env.staging -f infrastructure/docker-compose.yml -f infrastructure/docker-compose.staging.yml up -d --no-deps --force-recreate api
```

`docker compose down -v`, migration downgrade veya model/data silme kullanılmaz.
DB volume'ları ve cihaz geçmişi bu rollback'in parçası değildir. `.env`/sırlar
Git'e veya olay kaydına eklenmez. Image sürümünü geri almak gerekirse ayrıca
dağıtım yönetiminin onaylı önceki image prosedürü izlenir.

## Doğrulama ve yeniden açma

- `/api/v1/health/ready`: snapshot ready, `nlp_mode=rules`; Zero-DB çekirdeğinde
  DB degraded olsa da parse yolu çalışabilir.
- `/api/v1/search/parse`: 200, parser sürümü korunmuş, `onnx_model_version=null`.
  NOT/OR, fiyat ve çözümlenemeyen koşullar kaybolmamalı.
- Bir kriteri `user_edit` yapıp `/resolve` çalıştır: NLP yeniden çağrılmaz.
- Model worker'ının kapandığını ve `compared` sayacının artmadığını kontrol et.
  Aynı process'te disabled sayacı artabilir; restart'ta tüm sayaçlar sıfırlanır.
- Olay kaydına yalnız sürüm/hash, timestamp, toplu sayaç ve sonuç yaz; sorgu/ses/PII yazma.

Yerel regresyon kanıtı: `uv run --extra inference pytest tests/unit/test_d53_shadow.py tests/unit/test_d54_observability.py -q`.
Rules rollback, bozuk/eksik bundle ile worker oluşturulmadan test edilir.
Serving kodunda training framework import'u yasaktır; serving process'inde eğitim yapılmaz.

Shadow'u tekrar açmak ancak neden giderildikten ve D50 hash'li artifact ile
yerel parity/deadline testleri geçtikten sonra kontrollü restart ile yapılır:
`HEH_NLP_MODE=shadow` + mutlak read-only bundle yolu. Otomatik yeniden açma yoktur.
Aktif hybrid rollout bu prosedürle açılmaz; D55 ve bağımsız kalite kapıları gerekir.
