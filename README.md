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

## Windows'ta Kurulum ve Çalıştırma (1 Dakika)

1. Bilgisayarınızda **Python 3.10+** yüklü değilse [python.org/downloads](https://www.python.org/downloads/) adresinden indirin (kurulumda **"Add Python to PATH"** kutucuğunu işaretleyin).
2. `linguapop` klasöründeki **`baslat.bat`** dosyasına çift tıklayın.
   - İlk çalıştırmada sanal ortamı (`.venv`) oluşturur ve yalnızca tek bağımlılık olan `PySide6` paketini kurar.
   - Ardından konsol penceresi açmadan arka planda çalışır ve sağ alttaki **Windows sistem tepsisinde (L ikonu)** görünür.

### Tek Dosya `.exe` Oluşturma (İsteğe Bağlı)

Klasördeki **`exe_olustur.bat`** dosyasına çift tıklarsanız `dist\LinguaPop.exe` üretilir. Bu dosyayı istediğiniz yere taşıyıp Python gerekmeden çalıştırabilirsiniz.

## Kullanım İpuçları

- **Anlık Arama:** Chrome, PDF veya herhangi bir belgede İngilizce kelime/ifade seçin → **`Ctrl+Shift+D`** basın.
- **Pencereyi Sabitleme:** Pop-up'ın dışarı tıklayınca kapanmasını istemiyorsanız üstteki **`📌`** simgesine tıklayın.
- **Manuel Arama:** Sistem tepsisindeki **L** ikonuna sol tıklayın veya pop-up içindeki **`🔍`** simgesini kullanın.
- **Kapatma:** **`Esc`** tuşuna basın veya pop-up dışına tıklayın.
- **Windows Başlangıcında Çalıştırma:** Sistem tepsisinden **Ayarlar → Windows açıldığında otomatik başlat** seçeneğini açın.
