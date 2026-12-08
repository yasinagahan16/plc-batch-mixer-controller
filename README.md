# SCL Batch Mixer Controller

Siemens TIA Portal ve PLCSIM için hazırlanmış, SCL tabanlı bir partili karıştırıcı kontrol projesi. Uygulama; iki kademeli dolum, karıştırma/ısıtma, boşaltma ve kilitlemeli arıza davranışını kapsar. PLCSIM doğrulamasında `FB_Sim_Process`, seviye ve sıcaklık proses değerlerini aktüatör komutlarına bağlı rampalarla üretir.

> **Güvenlik notu:** Bu proje eğitim ve portföy amaçlıdır. Standart PLC mantığı, simülasyon veya bu dokümantasyon güvenlik PLC'si, bağımsız emniyet devreleri, proses tehlike analizi ya da makine emniyeti doğrulamasının yerine geçmez. Gerçek makineye bağlamadan önce yetkin mühendislik incelemesi ve uygun emniyet doğrulaması gerekir.

## Proje hedefi

| Alan | Hedef |
|---|---|
| PLC | Siemens S7-1200 CPU 1214C DC/DC/DC |
| Firmware | V4.4 |
| Mühendislik yazılımı | TIA Portal V16 |
| Simülasyon | S7-PLCSIM |
| Programlama dili | SCL |

Amaç, yalnızca Watch Table üzerinden elle proses değerleri değiştirmek yerine, tekrarlanabilir PLCSIM senaryoları için otomatik proses rampası kullanmak ve blok mimarisini GitHub portföyünde anlaşılır biçimde belgelemektir. HMI denemesi kapsam dışıdır; doğrulama Watch Table ve simülasyon bloğuyla yapılır.

## Depo yapısı

```text
plc-batch-mixer-controller/
├── docs/
│   └── io_and_alarms.md
├── plc_project/              # Native TIA Portal V16 project and its project data
│   └── plc_project.ap16
├── plc_src/
│   ├── BatchMixer_Blocks.scl # Three exported FBs
│   ├── BatchMixer_Blocks2.db # Global and instance DB definitions
│   └── scl_templates/        # Generic examples; not the active PLC blocks
├── sim/
│   └── plant_dynamics_sim.py
├── .gitignore
└── README.md
```

## Mimari

| Blok / DB | Sorumluluk |
|---|---|
| `Main [OB1]` | LAD ile yazılmış ana çevrimdir; DB ve FB çağrılarını bağlar. Ağ mantığı yerel TIA projesindedir, SCL dışa aktarımında yoktur. |
| `DB_IO_Map` | `Start_Btn`, `Stop_Btn`, `E_Stop`, `Reset_Btn`, `Tank_Level`, `Tank_Temp` ve vana/karıştırıcı/ısıtıcı çıkışları gibi proses etiketlerini toplar. |
| `DB_Batch_Config` | `Target_Level_A`, `Target_Level_B`, `Target_Temp`, `Max_Temp_Limit`, `Max_Level_Limit` ve proses parametrelerini tutar. |
| `DB_Alarms` | `E_Stop_Alarm`, `OverTemp_Alarm`, `OverLevel_Alarm`, `Fault_Active` ve `Fault_Code` alanlarını tutar. |
| `FB_Alarm_Handler` | E-Stop, yüksek sıcaklık ve yüksek seviye alarmlarını latch eder; güvenli koşul ve reset ile temizler. |
| `FB_Batch_StateMachine` (`FB2`) | `#step` ve `CASE` yapısıyla çevrimi yönetir; normal adımlar ve `FAULT` durumunu yürütür. |
| `FB_Sim_Process` (`FB3`) | Simülasyon etkin olduğunda `Tank_Level` ve `Tank_Temp` değerlerini vana, boşaltma ve ısıtıcı komutlarına bağlı rampa modeliyle günceller. |

OB1'deki gerçek çağrı sırası ve DB bağlantıları TIA Portal'da kontrol edilmiştir; `Enable_Sim` girişi `FALSE`'a bağlıdır. Simülasyon bloğunun ürettiği değerleri denemek için yalnızca PLCSIM testinde bu bağlantıyı bilinçli olarak etkinleştirin. Alarm/arıza kilidinin simüle edilmiş çıkışları da kapattığını doğrulayın.

### Depo içeriği ve kaynak doğruluğu

`plc_project/plc_project.ap16`, TIA Portal V16 yerel proje dosyasıdır. [`plc_src/BatchMixer_Blocks.scl`](plc_src/BatchMixer_Blocks.scl) içindeki üç FB ve [`plc_src/BatchMixer_Blocks2.db`](plc_src/BatchMixer_Blocks2.db) içindeki DB tanımları TIA projesinden dışa aktarılmıştır. OB1 LAD olarak yerel TIA projesinde bulunur; SCL dışa aktarımında yoktur. `TIAProjectTexts.xlsx` ise kullanıcı/sistem metinlerini ve açıklamaları taşır, LAD ağlarını veya çağrı sırasını içermez; bu nedenle kaynak dosyası olarak depoya eklenmemiştir. `plc_src/scl_templates/` içindeki örnekler gerçek blokların birebir karşılığı değildir. Yerel TIA projesini paylaşırken sürüm uyumluluğunu ve dosya boyutunu değerlendirin; büyük arşivler için Git LFS veya GitHub Release kullanmayı düşünün.

### Kaynak dosyalarının bağımlılıkları

`BatchMixer_Blocks.scl` dosyası üç FB tanımını; `BatchMixer_Blocks2.db` ise `DB_IO_Map`, `DB_Batch_Config`, `DB_Alarms` ve üç FB instance DB'sinin tanımlarını içerir. OB1 LAD mantığı `.ap16` içindeki yerel TIA projesindedir. Kaynak incelemesini kolaylaştırmak için OB1 çağrı sırasını ve ilgili LAD ağlarını README'de açıklayın veya hassas bilgi içermeyen ekran görüntüleri ekleyin.

DB dışa aktarımında bütün bloklar `NON_RETAIN` olarak işaretlenmiştir. Özellikle alarm latch'lerinin PLC yeniden başlatıldığında korunmasının gerekip gerekmediğini proje gereksinimine göre doğrulayın; bu davranış mevcut DB kaynağında kalıcı değildir.

## Durum makinesi

| `#step` | Durum | Davranış / geçiş |
|---:|---|---|
| `0` | `IDLE` | Bekler. `Start_Btn` tetiklendiğinde `10` adımına geçer. Başlangıç seviyesi `Target_Level_A` değerini zaten karşılıyorsa `10` adımı bir çevrim içinde tamamlanıp `20`'ye ilerleyebilir. |
| `10` | `DOSING_A` | `Valve_A` açılır. `Tank_Level >= Target_Level_A` olduğunda `20`'ye; `Stop_Btn` ile `0`'a geçer. |
| `20` | `DOSING_B` | `Valve_B` açılır. `Tank_Level >= Target_Level_B` olduğunda `30`'a; `Stop_Btn` ile `0`'a geçer. |
| `30` | `MIXING_HEATING` | Hedef sıcaklığa ulaşana kadar `Agitator` ve `Heater` etkinleştirilir. Hedef sıcaklıkta `40`'a; `Stop_Btn` ile `0`'a geçer. |
| `40` | `DISCHARGING` | `Discharge_Valve` açılır. `Tank_Level <= 2.0` olduğunda veya `Stop_Btn` ile `0`'a döner. |
| `90` | `FAULT` | Proses çıkışları pasiftir. `Fault_Active` temizlenip `Reset_Btn` basıldığında `0`'a döner; çevrim otomatik devam etmez. |

`Start_Btn` ve `Reset_Btn` gibi operatör komutlarını test ederken kısa bir `FALSE → TRUE → FALSE` darbesi kullanın. Buton `TRUE` kalırsa durum makinesi `IDLE`'a döner dönmez yeni bir çevrim başlayabilir. Tam davranışın ilgili SCL koşulları ve PLCSIM Watch Table üzerinden doğrulanması gerekir.

## Arıza kodları

`BatchMixer_Blocks.scl` içinde şu kodlar uygulanmıştır:

| Kod | SCL'de uygulanan anlam |
|---:|---|
| `0` | Normal — aktif alarm yok |
| `10` | E-Stop alarmı |
| `20` | Yüksek sıcaklık alarmı |
| `30` | Yüksek seviye alarmı |

Kod önceliği eşzamanlı alarmlarda `10 > 20 > 30` şeklindedir. Diğer kodlar henüz bu SCL'de uygulanmamıştır; gelecekte eklenecek alarm kodlarını gerçek blokla birlikte belgeleyin. Sıcaklık ve seviye alarmları reset için ilgili limitin 2.0 birim altına dönmeyi şart koşar.

## `FB_Sim_Process` kullanımı

Simülasyon bloğu gerçek bir PLCSIM/PLC donanım modeli değildir; proses değişkenlerinin basit rampa yaklaşımıyla otomatik hareket etmesini sağlar. Güncel SCL arayüzü ve `FB_Sim_Process_DB` `FALSE` ile başlar; OB1'deki `Enable_Sim` bağlantısı da `FALSE`'tır. PLCSIM testinde simülasyonu bilerek etkinleştirin. Fiziksel I/O'da simüle edilen `Tank_Level` ve `Tank_Temp` değerlerinin gerçek ölçümlerin üzerine yazılmasına izin vermeyin.

1. `DB_Batch_Config` veya blok arayüzünde simülasyon parametrelerini tanımlayın: `Enable_Sim`, `Cycle_Step_Sec`, `Fill_A_Rate`, `Fill_B_Rate`, `Discharge_Rate`, `Heat_Rate`, `Cool_Rate`, `Ambient_Temp`.
2. `FB_Sim_Process`'i OB1'de çağırın ve `Valve_A`, `Valve_B`, `Discharge_Valve`, `Heater` komutlarını girişlerine; `Tank_Level` ve `Tank_Temp` proses değişkenlerini çıkışlarına bağlayın. Parametre birimlerini ve çevrim süresini aynı ölçekte kullandığınızı doğrulayın.
3. PLCSIM testinde `Enable_Sim := TRUE` yapın ve başlangıç seviyesi/sıcaklığını belirleyin. Durum makinesinin rampalar üzerinden beklenen adımları geçtiğini izleyin.
4. Gerçek I/O ile çalışırken simülasyonu devre dışı bırakın. `Enable_Sim := FALSE` davranışının simüle edilen proses değerlerini yazmayı gerçekten durdurduğunu ve gerçek girişleri ezmediğini kaynak koddan doğrulayın; gerekiyorsa gerçek/simülasyon seçimini ayrı bir mod kilidiyle yapın.

> **TIA Portal SCL kaynak notu:** Hazır oluşturulmuş bir FB'nin kod alanına `FUNCTION_BLOCK ... VAR_INPUT ... END_VAR ... END_FUNCTION_BLOCK` başlığıyla tam bir dış kaynak gövdesi yapıştırmak, arayüz zaten blok arayüz editöründe tanımlı olduğu için çok sayıda “Tag not defined / A constant is not permitted here” derleme hatası oluşturabilir. Bu projede karşılaşılan çözüm, `Enable_Sim`, `Cycle_Step_Sec`, `Fill_A_Rate`, `Fill_B_Rate`, `Discharge_Rate`, `Heat_Rate`, `Cool_Rate` ve `Ambient_Temp` değişkenlerini FB'nin **Input** arayüz tablosunda tanımlamak; kod alanına yalnızca `BEGIN` ve `END_FUNCTION_BLOCK` arasındaki SCL gövdesini eklemek; sonra OB1 çağrısını bağlayıp **Compile → Download** yapmaktır. Dış kaynak dosyası içe aktarılıyorsa TIA sürümünün beklediği biçime göre tek bir yöntem kullanın; arayüzü iki kez tanımlamayın.

## PLCSIM doğrulama adımları

1. TIA Portal V16'da S7-1200 CPU 1214C DC/DC/DC hedefini ve PLCSIM bağlantısını seçin. Projeyi derleyin; uyarı ve hataları indirmeden önce inceleyin.
2. Tüm ilgili blokların instance DB'lerini oluşturun. OB1 çağrılarını ve `DB_IO_Map`, `DB_Batch_Config`, `DB_Alarms` bağlantılarını kontrol edin.
3. PLCSIM'e indirin ve Watch Table'da gerekli tag'leri izleyin. Değer yazarken ilgili satırın sol onay kutusunu işaretleyin ve **Modify** komutunu uygulayın.
4. Başlangıç için `E_Stop`'u sağlıklı/pasif durumda, `Reset_Btn` ve `Stop_Btn`'u `FALSE`, `Tank_Level`'ı `0.0` yapın; geçerli hedefleri girin. `Enable_Sim` açıksa simülasyon bloğunun da başlangıç değerlerini ezmediğini kontrol edin.
5. `Start_Btn`'a kısa bir darbe uygulayın (`TRUE`, ardından `FALSE`). `#step` ve çıkışları her adımda izleyin.
6. Aşağıdaki normal ve hata senaryolarını tekrarlayın. Her testten sonra fault reset uygulamadan önce arıza koşulunun gerçekten kalktığını ve butonların bırakıldığını doğrulayın.

### Önerilen test senaryoları

| Senaryo | Watch Table / simülasyon işlemi | Beklenen sonuç |
|---|---|---|
| Normal batch | Seviye `0.0`; geçerli doz ve sıcaklık hedefleri; E-Stop sağlıklı. Simülasyonu etkinleştirin ve Start darbesi verin. | `0 → 10 → 20 → 30 → 40 → 0`; aktüatörler yalnızca ilgili aşamada etkin. |
| Başlangıç seviyesinin yüksek olması | `Tank_Level`'ı `Target_Level_A` değerinin üstüne ayarlayıp başlatın. | `10` adımı aynı çevrimde tamamlanıp `20`'ye geçebilir. `10` adımını ayrıca gözlemek için önce seviyeyi `0.0` yapın. |
| E-Stop | Çalışma sırasında `E_Stop`'u aktif edin. | `step = 90`, proses çıkışları pasif, `Fault_Active` kilitli. E-Stop düzelse de reset olmadan otomatik devam etmez. |
| Yüksek sıcaklık | `30` adımında `Tank_Temp` değerini üst eşik üzerine çıkarın. | Arıza kodu/alarmlar güncellenir, `FAULT` ve çıkış kilidi gerçekleşir. |
| Yüksek seviye / sensör / sürücü | İlgili arıza girişini veya simüle edilen değeri hata eşiğine taşıyın. | İlgili alarm kaydedilir; reset öncesi arıza koşulu giderilmelidir. |
| Reset koşulları | Arıza aktifken reset deneyin; sonra arızayı giderip yeniden resetleyin. | Aktif arıza varken reset reddedilir. Güvenli koşullarda kabul edilerek `step = 0` olur; çevrim yeniden başlamaz. |
| Boşaltma / Stop | `step = 40` iken `Tank_Level <= 2.0` yapın veya `Stop_Btn` etkinleştirin. Ardından Start'ı `FALSE` yapmadan IDLE davranışını gözleyin. | `step = 0`; Start hâlâ `TRUE` ise sonraki çevrimde yeniden başlama riski vardır. Buton darbesini bırakın. |
| Simülasyonu devreden çıkarma | `Enable_Sim := FALSE` yapıp proses tag'lerini izleyin. | FB artık simülasyon değerlerini yazmamalı; bu koşulu gerçek girişlerle entegrasyondan önce doğrulayın. |

Hata testlerini PLCSIM'de ve gözetimli, fiziksel aktüatörlerden ayrılmış test ortamında yürütün. `E_Stop` yazılım etiketiyle emniyet fonksiyonunun doğrulandığını varsaymayın.

## Python proses modeli

`sim/plant_dynamics_sim.py`, PLC SCL bloğundan bağımsız, hafif bir tank seviyesi/sıcaklık modeli sunar. Python 3 ile ek bağımlılık gerektirmeden çalışır:

```powershell
python sim\plant_dynamics_sim.py --self-test
python sim\plant_dynamics_sim.py --scenario normal
python sim\plant_dynamics_sim.py --scenario overfill
python sim\plant_dynamics_sim.py --scenario sensor-fault
```

Bu betik `FB_Sim_Process` ile aynı model/parametre setine sahip olmak zorunda değildir; PLC davranışının birebir kanıtı veya emniyet doğrulaması olarak kullanılmamalıdır.

## GitHub portföyü için kontrol listesi

- [ ] `Main [OB1]` LAD çağrı sırasını TIA'da doğrula; README'de açıkla veya temizlenmiş ağ ekran görüntülerini ekle.
- [ ] Yeni alarm kodları uygulanırsa `Fault_Code` tablosunu SCL ile senkronize et.
- [ ] Derleme hedefini, firmware'i ve PLCSIM test tarihini/doğrulama kapsamını sonuçlarıyla birlikte kaydet; henüz doğrulanmamış testi başarılı olarak sunma.
- [ ] İsteğe bağlı ekran görüntülerini Watch Table ve PLCSIM'den, hassas proje/kişisel verileri göstermeyecek şekilde ekle.
- [ ] TIA arşivi eklenecekse boyutunu ve gizli proje verilerini kontrol et; büyük ikili dosyalar için Git LFS veya GitHub Release kullan.
- [ ] Gerçek tesise özgü IP/adresleme, kullanıcı bilgisi, lisans dosyası veya hassas proses reçetesi gibi verileri yayımlama.

Bu klasörde `plc_project.ap16` yerel TIA projesi, `plc_src/` altında üç FB ve DB dışa aktarımları bulunur. `Main [OB1]` dışa aktarımı eklendiğinde çağrı sırası da metin tabanlı olarak incelenebilir.

