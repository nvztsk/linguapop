# LinguaPop — Windows Anlık İngilizce-Türkçe Sözlük ve Bağlam Pop-up Uygulaması

Tarayıcıda (Chrome, Edge, Firefox), PDF okuyucularda (Adobe Acrobat, Foxit, SumatraPDF, Chrome PDF), Word veya herhangi bir Windows uygulamasında İngilizce bir **kelime, deyim veya cümle** seçip kısayola bastığınızda fare imlecinizin hemen yanında şık bir pop-up kartı açar.

## Öne Çıkan Özellikler

- **Her Uygulamada Çalışan Kısayol:** Varsayılan `Ctrl+Shift+D` (Ayarlar'dan `Alt+Q`, `Ctrl+Alt+D`, `Ctrl+Shift+T`, `F2` veya özel kısayola değiştirilebilir). Resmî Windows `RegisterHotKey` API'sini kullanır (yönetici izni veya keylogger kancası gerektirmez).
- **PDF Dostu Metin Temizleme:** PDF'lerden kopyalanırken satır sonlarında tire ile bölünen kelimeleri (`informa-\ntion` → `information`), tipografik ligatürleri (`ﬁ`, `ﬂ`) ve fazla satır sonlarını otomatik düzeltir.
- **Tamamen Ücretsiz API Altyapısı (API Anahtarı Gerekmez):**
  - **Ana Türkçe Çeviri + Nüanslar:** Sözcük türüne göre (İsim, Fiil, Sıfat, Zarf) gruplanmış anlamlar ve parantez içinde İngilizce bağlam nüansları.
  - **Bağlam & Kullanım Açıklaması:** İngilizce tanımlar ve örnek cümleler otomatik olarak Türkçeye çevrilir; aranan ifade cümle içinde vurgulanır.
  - **Eş Anlamlılar:** Tıklanabilir etiketler — bir eş anlamlıya tıklayarak doğrudan pop-up içinde gezinebilir ve `←` tuşuyla geri dönebilirsiniz.
  - **İsteğe Bağlı Gemini AI Desteği:** İsterseniz Ayarlar'dan ücretsiz bir Google AI Studio (Gemini) anahtarı ekleyerek deyimler ve ton için ekstra AI analizi de açabilirsiniz.
- **Sesli Telaffuz (US & UK + Cümle Okuma):**
  - Free Dictionary API üzerinden gerçek insan sesli **Amerikan (US)** ve **İngiliz (UK)** MP3 kayıtları.
  - Deyim ve çok kelimeli ifadeler için ücretsiz Google TTS sesli okuma + yerel önbellek.
  - İnternet yoksa Windows yerleşik ses sentezleyiciye (SAPI) otomatik geçiş.
- **Kelime Defteri & Anki / Excel Dışa Aktarma:** Bilmediğiniz kelimeleri `☆` ile kaydedin, geçmişte arayın, tek tıkla **CSV (Excel)** veya **Anki (.tsv)** kartı olarak dışa aktarın.
- **Pano Koruması:** Seçili metni yakaladıktan sonra panonuzdaki eski kopyalanmış metni otomatik geri yükler.

## Windows'ta Kurulum ve Çalıştırma (Tam Otomatik — Tek Tık)

Bilgisayarınızda **Python veya herhangi bir program kurulu olması gerekmez**, her şey otomatik kurulur:

1. Bu sayfanın üstünden yeşil **`<> Code`** → **`Download ZIP`** ile indirin ve klasörü çıkarın.
2. Klasördeki **`baslat.bat`** dosyasına çift tıklayın:
   - Python 3.10+ yüklü değilse resmi **Python 3.12** yönetici izni gerekmeden otomatik indirilir ve kurulur (`winget` veya doğrudan `python.org`).
   - Gerekli kütüphane (`PySide6`) otomatik indirilir (yavaş internet için 120 sn zaman aşımı + 10 otomatik yeniden deneme destekli).
   - Kurulum bitince **LinguaPop** ekranda **"Hazır! ✨"** penceresiyle açılır; sonraki açılışlarda doğrudan anında başlar.

### Tek Dosya `.exe` Oluşturma (İsteğe Bağlı)

Klasördeki **`exe_olustur.bat`** dosyasına çift tıklayın:
- Python, `PySide6` ve `PyInstaller` eksikse hepsini otomatik indirip kurar ve **`dist\LinguaPop.exe`** dosyasını oluşturup klasörü otomatik açar.
- Üretilen `LinguaPop.exe` tamamen tek dosyadır; Python olmayan başka Windows bilgisayarlarda hiçbir kurulum gerekmeden çift tıklanarak çalışır.

## Kullanım İpuçları

- **Anlık Arama:** Chrome, Edge, PDF okuyucu veya herhangi bir belgede İngilizce kelime/ifade seçin → **`Ctrl+Shift+D`** basın.
- **Pencereyi Sabitleme:** Pop-up'ın dışarı tıklayınca kapanmasını istemiyorsanız üstteki **`📌`** simgesine tıklayın.
- **Manuel Arama:** Sağ alttaki sistem tepsisindeki **L** ikonuna *(gizliyse saat yanındaki `^` okunun içinde)* sol tıklayın veya pop-up içindeki **`🔍`** simgesini kullanın.
- **Kapatma:** **`Esc`** tuşuna basın veya pop-up dışına tıklayın (uygulama arka planda çalışmaya devam eder).
- **Windows Açılışında Arka Planda Otomatik Başlatma:** Sistem tepsisindeki **L** ikonuna sağ tıklayın → **Ayarlar → Windows açıldığında otomatik başlat** kutusunu işaretleyip kaydedin. Bilgisayar her açıldığında pencere çıkarmadan tamamen sessizce arka planda başlar.
- **Otomatik Güncelleme:** Uygulama açılışta arka planda GitHub'daki yeni sürümleri kontrol eder ve yeni sürüm geldiğinde kelime defterinizi/ayarlarınızı koruyarak tek tıkla günceller (istediğiniz zaman sistem tepsisinden **Güncellemeleri Kontrol Et** veya klasördeki **`guncelle.bat`** ile de güncelleyebilirsiniz).
