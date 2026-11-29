# ADR-0006 — W9 izole, sabit bütçeli çok görevli eğitim

29.11.2026. Kullanıcının eski plana dönüş ve gerçek cihaz testlerini kodlama
sonuna bırakma kararı doğrultusunda W9 çevrimdışı araştırması uygulanmıştır.
Bu karar fiziksel STT/veri bağımsızlığı eksiklerini kapatmaz.

`ml/` Python 3.12 / uv kilidiyle API'den ayrıdır. Transformers 4.57.6, Torch
2.8.0 ve safetensors kullanılır. Windows CUDA 12.8 wheel'i, Linux CI CPU wheel'i
resmî PyTorch indeksinden açık paket kaynağıyla gelir. Global Python ve API'nin
bağımlılıklarına Torch eklenmez. Yeni veri altyapısı veya Trainer katmanı yerine
625 kaydı yöneten küçük doğrudan PyTorch döngüsü seçildi; Datasets bağımlılığına
bu boyutta ihtiyaç yoktur. ONNX/quantization paketleri W10'da gerçek ihtiyaçla eklenir.
Konfigürasyon standart kütüphane TOML ile okunur; ek YAML bağımlılığı gerektirmez.

DistilBERTurk birincil araştırma adayı, BERTurk üst maliyetli referanstır. Kaynak
commit'leri registry'de sabittir; `trust_remote_code=False` ve safetensors zorunludur.
Paylaşılan encoder'ın üç başlığı slot/kategori/OOD öğrenir. Kritik fiyat/birim ve
NOT/OR kurallarda kalır. Etiket uzayı, ağırlıklar ve gradient güncellemeleri yalnız
train'den gelir; checkpoint seçimi dev üzerinden yapılır. Teste göre ayar aranmaz.

İlk FP16 denemesinde gradient overflow ilk epoch tamamlanmadan yakalandı; bu
başarısız deneme başarılı eğitim diye sayılmadı. Desteklenen GPU'da BF16 kullanıldı.
FP16 yolu GradScaler'ın overflow adımını atlamasına izin verir, atlanan güncellemeyi
kaydeder; CPU/BF16 yollarında nonfinite gradient hatadır. Başarılı koşularda atlanan
güncelleme sıfırdır. CUDA talebi karşılanamazsa sessiz CPU fallback yerine hata verilir.

Checkpoint'ler Git dışında `model.safetensors` olarak kalır. Kod/korpus/registry/
config/kilit/checkpoint hash'leri, loss ve dev eğrisi, tekrar yükleme parity'si ve
model kartları saklanır. CI küçük rastgele encoder'larla optimizer/checkpoint ve
tam eğitim smoke testini ağsız çalıştırır; pretrained ağırlık indirmez veya eğitmez.
İki tam Distil eğitimi bu makinede aynı checkpoint/eğri/tahminleri üretmiştir;
bu, farklı GPU/seed üzerinde determinism veya bağımsız genelleme iddiası değildir.

M0/M1/M2 karşılaştırması [W9 kapısında](../quality/nlp-w9-gate.md) kayıtlıdır.
Yeni yanlış adaylar yüzünden model doğrudan API'ye alınmaz. W10 kural öncelikli
birleştirme, güven kalibrasyonu ve ONNX kıyaslamasıyla ilerler. Cihaz/bağımsız kabul
ve ürün yayın kapıları açık kalır.

Kaynaklar: [PyTorch 2.8 kurulumları](https://pytorch.org/get-started/previous-versions/#v280),
[AMP 2.8](https://docs.pytorch.org/docs/2.8/amp.html),
[Hugging Face token classification](https://huggingface.co/docs/transformers/tasks/token_classification).
