# HandPilot Car — VS Code ile çalıştırma

Bu paket bağımlılıksız, statik bir web arayüzüdür. `npm install` veya ek bir derleme işlemi gerekmez.

## VS Code ile çalıştırma

1. ZIP dosyasını bir klasöre çıkarın.
2. Visual Studio Code'u açın.
3. **File → Open Folder** ile çıkardığınız `HandPilotCar-Web-Arayuzu` klasörünü seçin.
4. VS Code terminalini açın: **Terminal → New Terminal**.
5. İşletim sisteminize uygun komutu çalıştırın:

### macOS / Linux

```bash
python3 -m http.server 4173
```

### Windows

```powershell
py -m http.server 4173
```

6. Tarayıcıda şu adresi açın:

```text
http://localhost:4173
```

Sunucuyu durdurmak için terminalde `Control + C` tuşlarına basın.

## Daha kısa yöntemler

- macOS'ta `baslat.command` dosyasına çift tıklayabilirsiniz.
- Windows'ta `baslat.bat` dosyasına çift tıklayabilirsiniz.
- VS Code'da **Terminal → Run Task → HandPilot web sunucusunu başlat** görevini çalıştırabilirsiniz.

## Düzenlenecek temel dosyalar

- `index.html`: Sayfa içeriği ve bölümler
- `styles.css`: Tasarım, responsive düzen ve animasyonlar
- `app.js`: Kaydırma geçişleri ve araç simülasyonu
- Ana kumanda görseli tamamen `index.html` ve `styles.css` içinde kodla oluşturulur.
- Kumandanın kırılma mesafesi ve dönüş açıları `app.js` içindeki `breakProgress` bölümünden değiştirilebilir.

> Not: `index.html` dosyasını doğrudan çift tıklayarak da açabilirsiniz; ancak en doğru sonuç için yerel sunucu yöntemi önerilir.

## Canlı sürüş (kamera + model + ESP32)

Sitedeki **Canlı sürüş** bölümü kamerayı, modeli ve aracı gerçekten kullanır. Bunun için düz `http.server` yerine proje kökünden köprü sunucusu çalıştırılır:

```bash
source .venv/bin/activate        # requirements.txt kurulu olmalı
python web_server.py             # http://localhost:4173
python web_server.py --url http://192.168.4.1   # araç adresi elle (boşsa otomatik bulunur)
```

- Sunucu açılınca kamera ve model hemen çalışır; araç bağlı olsun olmasın tahmin ekranda görünür.
- Kamera görüntüsü koyu siyah-beyaz, el iskeleti renkli (avuç mor, her parmak ayrı renk). Model renkli kareyle çalışır.
- Sağ panel: aracın durumu, bağlantı, sınıf olasılıkları ve büyük puntoyla modelin tahmini (GAZ / GERİ / SOL / SAĞ).
- **Sürüşü başlat:** hareketler araca gider. Araç bağlı değilse sürüş ekranda simüle edilir. Araç sonradan bağlanırsa sürüş güvenlik için kapanır.
- **DUR** (ya da Space): araca `/stop` gider, sürüş kapanır; kamera açık kalır. Sekme kapanınca da araç durur.
- Araç arka planda aranır (`handpilot.local`, `192.168.4.1`, sonra laptopun bulunduğu ağ). Bağlantı 5 sn koparsa yeniden aranır.
- Kamera kaybolursa araç hemen durur, kamera kendiliğinden yeniden açılır.
- Sürüş kayıtları `logs/drive_*.csv` dosyasına yazılır (`main.py` ile aynı biçim).

**Telefon hotspot'u ile:** araç ve laptop aynı hotspot'a bağlanır. iPhone'da "Uyumluluğu En Üst Düzeye Çıkar" açık olmalı (ESP32 yalnızca 2.4 GHz görür). Hotspot adı ve şifresi `firmware/handpilot_esp32/wifi_secrets.h` dosyasına yazılır (git'e gitmez). Araç hotspot'u bulamazsa kendi `HandPilot-Car` ağını açar ve hotspot'u arka planda denemeye devam eder.

Site düz statik sunucuyla açılırsa Canlı sürüş bölümü "sunucu çalışmıyor" uyarısı gösterir; simülasyon normal çalışır.

## Araç bağlantısı: USB kablo ya da WiFi

`web_server.py` aracı önce **USB kablosunda** arar (kablo takılıysa WiFi gerekmez, gecikme ~3 ms), bulamazsa WiFi'da (hotspot ya da aracın kendi ağı). Kablo çekilince 5 sn içinde WiFi'a geçer. Arayüzde bağlantı türü yazar: `USB kablo · 3 ms` ya da `WiFi · 40 ms`.

## Aracın üstünde (ESP32)

Site, aracın dosya sistemine de yüklenebilir. Araç açıkken tarayıcıda aracın adresi açılınca (ör. `http://handpilot.local` ya da `http://192.168.4.1`) site gelir:

```bash
bash tools/esp32_site_yukle.sh             # yalnızca siteyi yükler (kart USB ile bağlı)
FIRMWARE=1 bash tools/esp32_site_yukle.sh  # önce araç yazılımını, sonra siteyi yükler
```

- Araçtan açılan sitede tanıtım ve simülasyon çalışır. **Canlı sürüş (kamera + model) laptopta çalışır**; bunun için `python web_server.py` gerekir.
- Araç giderken site dosyaları sunulmaz (sürüş komutları gecikmesin).
- `web-arayuzu/` değişince siteyi araca yeniden yüklemek gerekir.
