# I/O, proses adımları ve alarmlar

Bu belge, [`plc_src/BatchMixer_Blocks.scl`](../plc_src/BatchMixer_Blocks.scl) içindeki üç FB ve [`plc_src/BatchMixer_Blocks2.db`](../plc_src/BatchMixer_Blocks2.db) içindeki DB tanımlarını temel alır. Global DB'ler dışa aktarılmıştır. OB1 LAD mantığı yerel `.ap16` projesindedir; `TIAProjectTexts.xlsx` yalnızca metin/açıklama bilgisi içerir, ladder ağlarını veya çağrı sırasını içermez. OB1 çağrı sırasını TIA'da doğrulayın ve portföy için dokümante edin.

## Blok ve DB arayüzü

| Öğe | İçerik / sorumluluk |
|---|---|
| `DB_IO_Map` | Komutlar, proses ölçümleri ve aktüatör komutları |
| `DB_Batch_Config` | `Target_Level_A`, `Target_Level_B`, `Target_Temp`, `Max_Temp_Limit`, `Max_Level_Limit` ve simülasyon/proses parametreleri |
| `DB_Alarms` | `E_Stop_Alarm`, `OverTemp_Alarm`, `OverLevel_Alarm`, `Fault_Active`, `Fault_Code` |
| `FB_Alarm_Handler` | Üç alarmı latch eder; güvenli reset koşullarında temizler |
| `FB_Batch_StateMachine` | `#step` ve `CASE` ile batch sıralaması; `Fault_Active` olduğunda çıkışları kapatır |
| `FB_Sim_Process` | `Enable_Sim` etkin olduğunda PLCSIM proses değerleri rampası |
| `Main [OB1]` | DB'leri ve blokları çağırır, arayüz bağlantılarını yapar |

### Girişler ve komutlar

| Tag | İşlev |
|---|---|
| `Start_Btn` | Yeni batch başlatma isteği. Watch Table testinde kısa darbe kullanın. |
| `Stop_Btn` | Durum makinesinde `DOSING_A`, `DOSING_B`, `MIXING_HEATING` ve `DISCHARGING` adımlarından `IDLE`'a döndürür. |
| `E_Stop` | E-Stop durumu. Aktif olduğunda arıza durumuna geçişi tetiklediği bildirilmiştir. Güvenlik devresinin kendisi standart PLC mantığıyla ikame edilemez. |
| `Reset_Btn` | Arıza nedeni giderilip reset koşulları sağlandıktan sonra kilidi temizleme isteği. |
| `Tank_Level` | Tank seviye proses değeri; dokümante edilen boşaltma eşiği `2.0`'dır. Birim/ölçek projede doğrulanmalıdır. |
| `Tank_Temp` | Tank sıcaklık proses değeri; eşik ve ölçek projede doğrulanmalıdır. |

### Aktüatör komutları

| Tag | Kullanım |
|---|---|
| `Valve_A` | A maddesi dolumunda etkin. |
| `Valve_B` | B maddesi dolumunda etkin. |
| `Agitator` | Karıştırma adımında etkin. |
| `Heater` | Isıtma ihtiyacı sırasında etkin; yüksek sıcaklık/arızada güvenli biçimde kapatılmalı. |
| `Discharge_Valve` | Boşaltma adımında etkin. |

`DB_Batch_Config` hedef dolum seviyelerini, hedef/üst sıcaklık değerlerini ve proses parametrelerini tutar. `FB_Sim_Process` arayüzünde bildirilen parametreler: `Enable_Sim`, `Cycle_Step_Sec`, `Fill_A_Rate`, `Fill_B_Rate`, `Discharge_Rate`, `Heat_Rate`, `Cool_Rate`, `Ambient_Temp`. Güncel SCL arayüzü ve `FB_Sim_Process_DB` `Enable_Sim := FALSE` ile başlar. OB1'in bu girişi sabit `TRUE`'ya bağlamadığını doğrulayın; PLCSIM'de simülasyonu test amacıyla bilerek etkinleştirin. Fiziksel I/O'da simülasyonun gerçek ölçümleri ezmesine izin vermeyin.

DB dışa aktarımı üç global DB'yi (`DB_IO_Map`, `DB_Batch_Config`, `DB_Alarms`) ve üç FB instance DB'sini (`FB_Alarm_Handler_DB`, `FB_Batch_StateMachine_DB`, `FB_Sim_Process_DB`) içerir. OB1 LAD çağrı sırasını TIA'da doğrulayın; gerekirse güvenli, hassas bilgi içermeyen ağ ekran görüntüleriyle belgeleyin. DB'ler `NON_RETAIN` olarak işaretlidir; PLC yeniden başlatıldığında alarm latch'lerinin korunması gerekip gerekmediğini ayrıca değerlendirin.

## Durum makinesi (`#step`)

| Adım | Durum | İşlem ve geçiş |
|---:|---|---|
| `0` | `IDLE` | Bekleme. `Start_Btn` ile `10`'a geçer. Seviye A hedefini zaten karşılıyorsa `10` koşulu hemen sağlanıp `20`'ye geçebilir. |
| `10` | `DOSING_A` | `Valve_A` açılır; `Tank_Level >= Target_Level_A` olunca `20`'ye, `Stop_Btn` ile `0`'a geçer. |
| `20` | `DOSING_B` | `Valve_B` açılır; `Tank_Level >= Target_Level_B` olunca `30`'a, `Stop_Btn` ile `0`'a geçer. |
| `30` | `MIXING_HEATING` | Hedef sıcaklığa ulaşana kadar `Agitator` ve `Heater` etkinleştirilir; hedefte `40`'a, `Stop_Btn` ile `0`'a geçer. |
| `40` | `DISCHARGING` | `Discharge_Valve` açılır; `Tank_Level <= 2.0` veya `Stop_Btn` etkin olduğunda `0`'a döner. |
| `90` | `FAULT` | Çıkışlar kapalıdır. `Fault_Active` temizlenip `Reset_Btn` etkin olduğunda `0`'a döner; otomatik devam etmez. |

Gerçek kontrol kodunda her adımın bütün çıkışları tanımlı olmalı ve arıza/stop geçişinde istenmeyen bir çevrimlik çıkış darbesi oluşmadığı test edilmelidir. `Start_Btn` veya `Stop_Btn` IDLE'a geçiş anında hâlâ `TRUE` ise yeniden başlatma veya tekrar geçiş riski vardır; komut bırakma/kenar algılama davranışını doğrulayın.

## Arıza kilidi ve reset

Kaynak koddaki davranış:

1. E-Stop (`E_Stop`), yüksek sıcaklık (`Tank_Temp > Max_Temp_Limit`) veya yüksek seviye (`Tank_Level > Max_Level_Limit`) algılanınca ilgili alarm biti latch edilir.
2. Arıza aktifken batch çıkışları güvenli duruma alınır ve `#step = 90` olur.
3. Arıza girişinin normale dönmesi kilidi tek başına temizlemez.
4. `Reset_Btn`, E-Stop pasifken kabul edilir; sıcaklık ve seviye alarmları sırasıyla limitin en az `2.0` birim altına dönünce temizlenir.
5. Reset sonrası `Fault_Active` temizlenir ve sıralama `#step = 0` durumuna döner. Önceki batch kaldığı yerden sürdürülmez.

Gerçek çıkış güvenliği (ör. vananın enerjisizken fiziksel açık/kapalı pozisyonu), yalnızca PLC tag değerlerinden çıkarılamaz; elektrik/pnömatik tasarım ve risk analiziyle belirlenmelidir.

## `Fault_Code` eşlemesi

Bu kodlar mevcut dışa aktarılan SCL'de uygulanmıştır:

| Kod | Açıklama |
|---:|---|
| `0` | Normal — aktif arıza yok |
| `10` | E-Stop aktif |
| `20` | Yüksek sıcaklık |
| `30` | Yüksek seviye |

Eşzamanlı arızalarda öncelik `10 > 20 > 30` şeklindedir. Sensör/aktüatör arızaları veya zaman aşımı mevcut dışa aktarılan FB'de yoktur; eklendiğinde SCL, DB/HMI gösterimi ve `README.md` birlikte güncellenmelidir.

## PLCSIM kontrol listesi

- E-Stop'u sağlıklı/pasif, `Reset_Btn` ve `Stop_Btn`'u `FALSE` yapın; başlangıç seviyesini `0.0` ve parametreleri geçerli ayarlayın.
- Watch Table'da değiştirilecek tag satırını seçip sol onay kutusunu işaretleyin ve **Modify** işlemini uygulayın.
- `Start_Btn` için kısa `FALSE → TRUE → FALSE` darbesi verin; `#step`, proses tag'leri ve çıkışları izleyin.
- `Tank_Level` başlangıçta A hedefinden yüksekse `10` adımı bir çevrim içinde tamamlanabilir; bu adımı gözlemlemek için başlangıç seviyesini azaltın.
- E-Stop/yüksek sıcaklık/sensör arızası oluşturun; `#step = 90`, `Fault_Active`, `Fault_Code` ve çıkışların durumunu inceleyin.
- Arıza sürerken reset deneyin (reddedilmeli); arızayı giderdikten sonra resetleyin ve `#step = 0` olduğunu doğrulayın.
- `#step = 40` sırasında `Tank_Level <= 2.0` ve `Stop_Btn` koşullarını ayrı ayrı deneyin. IDLE'a dönerken `Start_Btn`'u bırakın.
- `Enable_Sim := FALSE` durumunda `FB_Sim_Process`'in proses tag'lerini artık yazmadığını ve gerçek/simülasyon değerlerini birbirine karıştırmadığını doğrulayın.

