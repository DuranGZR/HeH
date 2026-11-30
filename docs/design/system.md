# HEH referans tasarım sistemi

25 Kasım 2026. Görsel kaynak: [uygulama-görselleri.png](../../uygulama-görselleri.png).
Kullanıcının açık isteğiyle ana akış bu görsele göre yeniden düzenlendi.

## Ekran düzeni ve stil dili

- Ana ekranda büyük wordmark yerine ortalanmış ince çanta simgesi, her iki yanında WeDo stilinde 42 dp dairesel yarı saydam cam kapsüller (`<` ve `...`) ve tuval arkasında nefes alan yumuşak atmosferik parıltı katmanı yer alır.
- Çizgisiz, 366 dp çapına yumuşak geçişle yayılan radyal ışık süzmesi, cam çevre halkalı 154 dp mikrofon yüzeyi ve yumuşak gölge.
- Altta 236 × 60 dp eş merkezli kapsül (`borderRadius: 30` dış, `26` iç) ile yazı/ses geçişi yapılır. Büyük başlık ve açıklama ana ses görünümünden çıkarıldı; mikrofon izin bilgisi erişilebilir etikette korunur.
- Dinlemede dalga simgesi, “Dinliyorum...” ve yuvarlak cam durdurma düğmesi. İzin bekleme ve sonlandırma ayrı durumlardır; mikrofon otomatik açılmaz.
- Çözümlemede organik şekil, “Hazırlanıyor...” ve küçük altyazı. Reduce Motion animasyonu durdurur.
- Sonuçlarda iki ağırlıklı editoryal başlık (“Bulunan **kriterler**”) altında yarı saydam porselen/cam dış kart içinde pozitif kriter hapları, VEYA seçenek grupları ve kesikli kenarlı hariç tutulan/uygulanamayan kriter satırları konumlanır (teknik parametre açıklaması basılmaz, uyarı metinleri sadeleştirilir ve tek kelimelik metin geri dönüşünde aranan ifade üstte yinelenmez); altta yalnızca kenar gölgesi taşmayan Trendyol CTA ve “Aramanı düzenle” yer alır.
- Alttan açılan menüde yarı saydam cam sheet (`radius: 32`) ve yalnızca geçmiş, ayarlar ve hakkında yer alır; ayarlar sayfası gruplanmış cam kartlar halinde sunulur ve masaüstünde yüzen kart içine oturur.
- Yazılı arama sayfanın ortasında “Aradığını **yaz.**” editoryal başlığı, otomatik odaklanmayan boş metin kutusu (boş gönderimde hafif yatay uyarı titremesi) ve ok ikonlu “Ara” düğmesiyle sunulur.

30.11 W12/D60: Sonuçta mevcut provider sınır notu kısa caption olarak CTA öncesinde
görünür tutulur; mobil kontrol ve Sponsorlu alan sınırlaması gizlenmez. Bu not
uyarıda zaten görünüyorsa tekrar basılmaz. Yeni teknik parametre/kanıt bilgisi veya
ikinci özet satırı eklenmez; mevcut kriter kartı ve CTA düzeni korunur.

## Renk, tipografi ve ikonlar

İki tonlu marka paleti: ana tuval Tahini Cream (`#ECDFC6`), ikincil yüzey ve ana metin/ikon/CTA Thunder Navy (`#1A2238`).
Açık temada tuval `#ECDFC6`, atmosferik parıltılar `#F7EFE0` / `#D8C5A3`, yarı saydam cam/porselen yüzeyler (`rgba(245, 236, 218, 0.68–0.90)` ve `rgba(255, 252, 245, 0.68)` kenar vurgusu), ikincil haplar `#E2D2B4`, ana metin, mikrofon yüzeyi ve birincil CTA `#1A2238` (`#ECDFC6` metin/ikon ile WCAG AA kontrastta) kullanılır.
Koyu temada ana tuval `#1A2238`, yükseltilmiş cam yüzeyler (`rgba(35, 44, 71, 0.70–0.90)`), ana metin ve birincil CTA `#ECDFC6` (`#1A2238` CTA yazısı ile) olur. Platform sistem fontu ve iki ağırlıklı editoryal başlık ölçeği (`400` / `700`) kullanılır; SF Pro yalnızca onu sağlayan platformda görünür.
İkonlar `frontend/src/components/HehIcon.tsx` içinde SVG konturlarıdır. SVG paketi Expo'nun önerdiği mevcut SDK uyumlu sürümdür.
Web geniş ekranlarda uygulama 430 dp genişliğinde ortalanır; sahte iPhone çerçevesi veya durum çubuğu çizilmez.

## İşlev ve doğruluk sınırı

Referanstaki yalın görünüm gerçek filtre durumunu gizleyemez. Uygulanamayan ve yalnız metne aktarılan kriterler kriter listesi içinde dürüst etiket ve nedeni ile gösterilir; kısmi aramalarda düğme “Kısmi aramayı aç” olur.
OR/NOT grupları, fiyat doğrulama, kaldırma/geri alma, güvenli dış bağlantı ve ağ hatasında korunmuş metin devam eder. Sonuç ekranındaki “Aramanı düzenle” metin veya son ses transkriptine geri döner.
Geçmiş henüz kaydedilmediğinden boş durum bunu açıkça söyler. Dil satırı mevcut Türkçe desteğini belirtir; sahte dil değiştirme veya geçmiş silme yapılmaz.

## Hareket dili ve 25 Kasım görsel rafinasyon

- Ekran ve mod içeriği yönlü geçişle (`280–420 ms`) belirir; geri dönüş (`<`) tuşlarında sayfa sağa kayarak söner (`190–210 ms`) ve açılır alanlar (tema seçici, fiyat editörü) yükseklik/opaklık geçişiyle açılıp kapanır; native rota 320 ms yatay geçiş kullanır.
- Mikrofon ışığı 2,8 saniyelik iki yönlü yumuşak nefes hareketi yapar; basış yayı %94 ölçeğe iner.
- Dinleme durumunda 9 çubuklu çok fazlı organik dalga formu ve merkezden dışa yayılan iki kademeli yumuşak ışık süzmesi çalışır.
- Çözümlemede dış orbital tarama yayı ve karşıt yönlü iki katmanlı organik çekirdek döner.
- Alt mod seçici (`236 × 60 dp`) eş merkezli yay hareketli kayan yüksek kontrastlı kapsül ve aktif/pasif ikon ölçek/opaklık geçişi kullanır.
- Menü alttan yarı saydam arka plan üzerinde kenarlıklı yüzeyle (`34 dp` köşe) açılır ve geçici bildirimler 3,2 sn sonra otomatik kapanır.
- Masaüstü webde `430 dp` gövde yuvarlatılmış yüzen kart içinde ortalanır; `TextInput` odak halkası ve fiyat editörü web taşması giderildi.
- `Reduce Motion` açıldığında tüm döngülü hareketler ve ölçek geçişleri durur/atlanır.
- Yerel web/API doğrulaması için geliştirme ortamında CORS yalnızca yerel Expo web kökenlerine (`localhost:8081` / `127.0.0.1:8081` / `19006`) izin verir; wildcard `*` yasaktır.

## Doğrulama

Webde 390 × 844 ve küçük/geniş ekran kontrolü; ilgili ekran görüntüleri `output/playwright/` altında tutulur. `pnpm check`: format, lint, TypeScript ve 88 Jest testi geçer. Canlı API araması, fiyat düzenleme, kriter kaldırma, kısmi arama uyarısı ve küçük ekranda kaydırarak CTA erişimi tarayıcıda kontrol edildi. Mikrofon ışığının kareler arasında değiştiği ve menünün açılıp kapandığı ayrıca doğrulandı.
Fiziksel iPhone/Android, VoiceOver/TalkBack, gerçek STT ve native SVG kurulumunun cihaz kabulü **VERIFY_REQUIRED**. Kaynak görsel tek bir tasarım panosudur; platform fontu/render farkları için piksel eşitliği iddiası yoktur.
