# HandPilot-Car 3B Sistem Simülasyonu

Bu, mevcut HandPilot web arayüzünden **ayrı** bir yerel uygulamadır. Aracın fotoğraflarına ve GitHub'daki yazılıma dayanarak dört tekerli şasi, pertinaks kart, ESP32, motor sürücüsü, pil ve güç hattını temsili ölçekte gösterir. Three.js 0.187.0 dosyaları MIT lisansıyla `vendor/` içinde tutulur; açılış için internet gerekmez.

## Windows'ta açma

1. ZIP dosyasını çıkarın. Bilgisayarda Python 3 kurulu olmalı.
2. Windows'ta `BASLAT-Windows.bat` dosyasını çift tıklayın. Tarayıcı otomatik açılır. Alternatif: bu klasörde `python simulation_server.py` çalıştırıp `http://127.0.0.1:4180` adresini açın.
3. Sanal ele dokunarak pozları sırayla değiştirin veya el pozu düğmelerinden birini seçin. Yumruk → ileri, açık avuç → geri, başparmak sola/sağa → hareket halindeyken kavis. Eli kameradan çekmek (el kaybı) → el 0,5 sn görünmezse araç durur; projede ayrı bir durdurma hareketi yoktur. Bağlantı kaybı → anında dur. Duruyorken yalnız başparmak aracı yürütmez.

Sanal el, kullanıcı seçimine dayalı **temsili bir gösterimdir**; burada kamera veya yapay zekâ sınıflandırması çalışmaz. Araç hareketi, yalnızca ekrandaki 3B modeli değiştirir. Canlı veri bağlantısı ve fiziksel araca komut gönderme özelliği bulunmaz. Bağlantı kaybı senaryosunda el görüntüsü gizlenir, “Sinyal yok” gösterilir ve sanal araç durur.

Ekrandaki dizüstü bilgisayar ve kamera çerçevesi, elin bilgisayara gösterilmesini canlandırır; yerel önizlemede gerçek kamera görüntüsü açılmaz. Sol/sağ pozları **iki ayrı el değil, aynı sağ elin başparmağının ekrana göre yönüdür**. Sol pozda avuç içi yönünden kapalı parmaklar ve sola açık başparmak görünür. Sağ pozda kamera **sağ elin sırtını** görür; kapalı parmaklar elin arkasında kalır ve yalnızca sağa açık başparmak belirgindir. Şekiller projenin güncel hareket tanımlarına göre çizilmiştir.

## Durum → görsel eşlemesi

| Görünen öğe | Görsel anlamı |
|---|---|
| Dört teker ve devre | Fotoğraflara dayanan yaklaşık parça düzeni |
| Sanal el | Seçilen el pozu; gerçek kamera görüntüsü değil |
| Araç konumu, teker animasyonu ve yön oku | Seçilen senaryonun temsili hareketi |
| El ve bağlantı kaybı | Aracı durduran güvenlik senaryosu |

## Kısa sunum sırası

1. Modeli döndürerek şasi, tekerler, pil, kart ve ESP32'yi gösterin.
2. Sanal elde ileri, geri, kavis ve bağlantı kaybı senaryolarını gösterin.
3. Bu gösterimin gerçek kamera ve fiziksel araçtan bağımsız olduğunu belirtin.

## Kontroller ve sınırlar

`node --test tests/state.test.mjs` ile durum kuralları sınanır. 3B görünüm WebGL gerektirir. Model, elektrik devresi veya firmware öykünücüsü değildir. Boyutlar fotoğraftan yaklaşık çıkarılmıştır; fiziksel gecikme, pil gerilimi ve teker hızı üretilmez.
