# Kitab mağazası data pipeline

Kiçik onlayn kitab mağazasının CSV fayllarını təmizləyib **SQLite** verilənlər bazasına yükləyən, təkrar-təkrar işə salına bilən pipeline. Yalnız Python standart kitabxanasından istifadə olunur (xarici paket yoxdur).

> **Niyə SQLite?** Tapşırıq PostgreSQL, DuckDB və SQLite-dan birini seçməyə icazə verir. Bu həcmdə (~2400 sətir) ayrıca server lazım deyil, repo asanlıqla işə düşür və başqası README-yə baxaraq dərhal yoxlaya bilir. Sxem və sorğular standart SQL-dir (window function, `ON CONFLICT` upsert), PostgreSQL-ə keçid kiçik dəyişiklik tələb edir.

## Necə işə salmaq

### Docker ilə (tövsiyə olunur)

```bash
docker compose up --build
```

Bu, təmizləmə + yükləmə + keyfiyyət yoxlamalarını + 5 SQL sorğusunu işə salır. Baza `db/bookstore.db` faylında qalır.

Bonus (inkremental yükləmə):

```bash
docker compose run --rm pipeline python -m pipeline.run --orders data/orders_2026_11_01.csv
```

### Docker olmadan (Python 3.10+)

```bash
python -m pipeline.run                                        # əsas yükləmə
python -m pipeline.run_queries                                # 5 sorğunun nəticəsi
python -m pipeline.run --orders data/orders_2026_11_01.csv    # inkremental yükləmə (bonus)
python -m unittest discover -s tests -v                       # testlər
```

## Layihənin strukturu

```
data/                CSV faylları (uydurma məlumat)
pipeline/clean.py    təmizləmə qaydaları (bazadan asılı deyil, test etmək asandır)
pipeline/load.py     UPSERT ilə yükləmə
pipeline/quality.py  yükləmədən sonrakı keyfiyyət yoxlamaları
pipeline/run.py      CLI giriş nöqtəsi
pipeline/run_queries.py   sql/q*.sql nəticələrini çap edir
sql/schema.sql       cədvəllər
sql/q1..q5_*.sql     analitik suallar (hər biri ayrı fayl)
tests/               unittest testləri (qaydalar, idempotentlik, inkremental)
```

## Tapılan məlumat problemləri və qərarlar

### customers.csv (326 sətir → 320 müştəri)

| Problem | Say | Qərar və səbəb |
|---|---|---|
| Şəhər yazılışı qarışıqdır: `Bakı`, `Baki`, `BAKU`, `baku`, ` Bakı` (başında boşluq), `Gence/Gəncə/GANJA`, `Sumqayit/SUMGAIT`, `Sheki`, `Lenkeran` və s. (15 variant, 5 şəhər) | 225 sətir | Boşluq təmizlənir, Azərbaycan hərfləri ASCII-yə çevrilib kiçik hərflə müqayisə olunur və lüğət vasitəsilə 5 kanonik adın birinə gətirilir (Bakı, Gəncə, Sumqayıt, Şəki, Lənkəran). Lüğətdə olmayan şəhər çıxsa pipeline xəta verir, səssizcə keçmir. |
| Tarix 3 formatda: `2024-07-04`, `19.06.2025`, `12/01/2024` | 146 sətir | Hamısı ISO `YYYY-MM-DD`-yə çevrilir. Nöqtəli/slashlı formatlarda birinci rəqəm 12-dən böyük ola bilir (31.12.2024), ikinci isə heç vaxt. Deməli format **gün/ay/il**-dir. |
| Eyni `customer_id` iki dəfə (6 id) | 6 sətir | Dublikatlar yalnız ad registrində fərqlənir (`ELNUR BABAYEVA` / `Elnur Babayeva`), qalan sahələr eynidir. Tam BÖYÜK hərfli olmayan variant saxlanılır. Başqa sahələrdə konflikt olsa, statistikada `duplicate_id_CONFLICT` görünərdi (hazırda 0). |
| Boş e-poçt | 21 sətir | `NULL` yazılır (uydurma e-poçt yaradılmır). E-poçt kiçik hərfə salınır. |

### products.csv (60 kitab)

| Problem | Say | Qərar və səbəb |
|---|---|---|
| Kateqoriya yazılışı: `Biznes/biznes ` (sonda boşluq), `Tarix/TARIX`, `Uşaq kitabları/usaq kitablari`, `BƏDİİ/bədii ədəbiyyat`, `texnologiya/Texnologiya/IT` | 27 sətir | Eyni normallaşdırma + lüğət. Nəticə 6 kateqoriya: Biznes, Tarix, Uşaq kitabları, Texnologiya, IT, Bədii ədəbiyyat. `BƏDİİ` və `bədii ədəbiyyat` eyni kateqoriya sayılır. `IT` ayrıca kateqoriya kimi saxlanılır (aşağıdakı sətrə bax). |
| `IT` kateqoriyası | 5 kitab | **Fərziyyə:** `IT` ayrıca kateqoriya ola bilər. Əgər birgə saxlamaq istəsək `CATEGORY_MAP`-də bir sətri dəyişmək kifayətdir. |
| Qiymət formatları: `22 AZN`, `25,00` (vergül), `12.5 AZN` | 30 sətir | `AZN` silinir, vergül nöqtəyə çevrilir, `float` olur. |
| Qiyməti boş olan 2 kitab (`P001`, `P045`) | 2 sətir | Bu kitabların bütün sifarişlərində qiymət sabitdir (12.50 və 18.00), ona görə kataloq qiyməti sifarişlərdən bərpa edilir. Qiymət sifarişlərdə fərqli olsaydı, boş qalardı və yoxlama xəbərdarlıq verərdi. |

### orders_2026_08_10.csv (2425 sətir → 2357 fakt + 43 karantin + 25 dublikat)

| Problem | Say | Qərar və səbəb |
|---|---|---|
| Vaxt 3 formatda: `2026-10-28T03:29:40`, `2026-09-06 17:19:32`, `05.10.2026 22:15` | hamısı | ISO `YYYY-MM-DD HH:MM:SS`. Saat qurşağı göstərilməyib, dəyişdirilmir (yerli vaxt qəbul olunur). |
| Status registri: `completed/Completed/COMPLETED` | 491 sətir | Kiçik hərfə salınır. 3 status qalır: `completed`, `cancelled`, `refunded`. Başqa status gəlsə sətir karantinə düşür. |
| Tam eyni sətirlər (eyni `order_id`, bütün sahələr eyni) | 25 sətir | Biri saxlanılır, qalanı atılır. Eyni `order_id` fərqli məzmunla gəlsə sonuncu qalır və statistikada ayrıca sayılır (hazırda 0). |
| **Mənfi miqdar** (`-1` … `-4`) | 18 sətir | **Karantin** (`rejected_orders`). Mənfi miqdar real satış deyil; geri qaytarma bunun üçün ayrıca `refunded` statusu ilə ifadə olunur. Mənfi işarəni sadəcə müsbətə çevirmək məlumatı uydurmaq olardı. |
| **Naməlum məhsul** `P999` (kataloqda yoxdur, qiymət 10.00) | 25 sətir | **Karantin.** Məhsulun kateqoriyası/adı məlum deyil, kitab üzrə hesabatlara qoşmaq olmur. Karantin cədvəlindədir, silinmir. Kataloq sonradan tamamlansa, yenidən yüklənə bilər. |
| **Boş müştəri** (`customer_id` yoxdur) | 44 sətir | **Saxlanılır**, `UNKNOWN` ("Naməlum müştəri") üzvünə bağlanır. Satış real olduğu üçün gəlir/sifariş sayı düzgün qalır. Yalnız müştəri üzrə təhlillərdə (şəhər, təkrar sifariş) ayrıca göstərilir və ya çıxarılır. |

Yoxlanılıb və problem tapılmayıb: bütün qeyri-boş `customer_id`-lər müştəri cədvəlində var, sifarişdəki `unit_price` kataloq qiyməti ilə həmişə üst-üstə düşür, tarixlər 2026-08-01 … 2026-10-31 aralığındadır.

## Gəlir qərarı

**Gəlirə yalnız `completed` sifarişlər daxildir.** `cancelled` sifariş heç vaxt pul gətirməyib, `refunded` isə pul geri qaytarılıb. Hər ikisini gəlirə daxil etmək gəliri şişirdərdi. Müqayisə üçün Q1-də bütün statuslar üzrə sifariş sayı (`orders_all`) də göstərilir. Gəlir = `quantity × unit_price` (satış anındakı qiymət, kataloq qiyməti yox).

## Model (ulduz sxemi)

```
dim_customer ─┐
dim_product  ─┼─< fact_orders >─ dim_date          rejected_orders (karantin)
```

| Cədvəl | Qranulyarlıq / rol |
|---|---|
| `fact_orders` | 1 sətir = 1 sifariş (hər sifarişdə bir kitab var). `quantity`, `unit_price`, `line_amount`, `status`, `source_file`. |
| `dim_customer` | Müştəri, şəhər, qeydiyyat tarixi, e-poçt (+ `UNKNOWN` üzvü). |
| `dim_product` | Kitab, kateqoriya, kataloq qiyməti. |
| `dim_date` | Gün, ay, il, `year_month`. Aylıq hesabatlar üçün. |
| `rejected_orders` | Fakta düşməyən sətirlər və səbəbi. |

**Niyə belə?** Analitik suallar (aylar, kitablar, şəhərlər, kateqoriyalar) "ölçülər üzrə qruplaşdırılan ədədlər"dir, ulduz sxemi bunu ən sadə JOIN-lərlə həll edir. Təmizləmə qaydaları (şəhər, kateqoriya) ölçü cədvəllərində bir dəfə tətbiq olunur və hər sorğuda təkrarlanmır. Fakt cədvəlində `line_amount` əvvəlcədən hesablanıb, `unit_price` satış anındakı qiyməti saxlayır (kataloq qiyməti sonradan dəyişsə tarixi gəlir pozulmur). Karantin cədvəli sayəsində heç bir sətir səssizcə itmir.

## İdempotentlik və inkremental yükləmə

Bütün yazmalar `INSERT … ON CONFLICT DO UPDATE` (upsert) ilə `order_id` / `customer_id` / `product_id` üzrə edilir, hamısı **tək tranzaksiyadadır**. Skripti neçə dəfə işə salsanız nəticə eynidir (bunu `tests/test_pipeline.py` yoxlayır: iki işə salmadan sonra bütün cədvəllərin məzmunu eynidir).

`orders_2026_11_01.csv` (68 sətir) = 60 yeni sifariş + 8 köhnə sifariş, hamısının statusu `completed → refunded` olub. Upsert nəticəsində yeni sifarişlər əlavə olunur, 8 köhnənin statusu yenilənir, dublikat yaranmır (fakt: 2357 → 2417 sətir; testdə `O000610` statusu `completed` → `refunded`). Bu yenilənmə gəlirdə də görünür, məsələn avqust gəliri 15406.60 → 15369.60.

*Məhdudiyyət:* upsert "son gələn fayl qalib gəlir" prinsipi ilə işləyir. Faylları xronoloji ardıcıllıqla yükləmək lazımdır (aşağıya bax).

## Məlumat keyfiyyəti yoxlamaları

Hər yükləmədən sonra `pipeline/quality.py` avtomatik işləyir. `ERROR` olanlar pipeline-ı dayandırır (çıxış kodu 1), `WARN` olanlar yalnız xəbərdarlıqdır:

- mənfi/sıfır miqdar, naməlum məhsul, naməlum müştəri, `dim_date`-də olmayan tarix (ERROR)
- `line_amount ≠ quantity × unit_price`, icazə verilməyən status, təkrarlanan e-poçt, boş kateqoriya (ERROR)
- qiyməti hələ də boş olan kitab, müştərisi naməlum sifarişlər (`UNKNOWN`), qeydiyyatdan əvvəl verilmiş sifariş, karantindəki sətir sayı (WARN)

## SQL nəticələri (əsas yükləmədən sonra, yalnız `orders_2026_08_10.csv`)

Sorğular `sql/` qovluğundadır. Bütün sorğularda yalnız `completed` sifarişlər sayılır ("real sifariş" anlayışı hər yerdə eynidir).

**1. Aylar üzrə gəlir və sifariş sayı** (`q1_monthly_revenue.sql`)

| month | revenue | orders_completed | orders_all |
|---|---|---|---|
| 2026-08 | 15406.6 | 649 | 798 |
| 2026-09 | 14678.8 | 608 | 749 |
| 2026-10 | 15153.6 | 669 | 810 |

**2. Gəlirə görə ən çox satan 5 kitab** (`q2_top5_books.sql`)

| product_id | title | category | revenue | units_sold |
|---|---|---|---|---|
| P038 | Kitab 38 | Tarix | 2100.0 | 60 |
| P022 | Kitab 22 | Texnologiya | 1680.0 | 48 |
| P007 | Kitab 7 | Biznes | 1505.0 | 43 |
| P053 | Kitab 53 | Tarix | 1435.2 | 48 |
| P006 | Kitab 6 | Biznes | 1375.4 | 46 |

**3. Şəhər üzrə gəlir və müştəri sayı** (`q3_city_revenue.sql`): `customers` = şəhərdə qeydiyyatlı, `buyers` = ən azı 1 completed sifariş verən

| city | customers | buyers | revenue |
|---|---|---|---|
| Bakı | 182 | 181 | 25098.4 |
| Gəncə | 55 | 55 | 7404.4 |
| Sumqayıt | 51 | 51 | 6885.0 |
| Şəki | 21 | 21 | 3358.2 |
| Lənkəran | 11 | 11 | 1626.8 |
| Naməlum | 0 | 1 | 866.2 |

`Naməlum` sətri müştərisi göstərilməyən sifarişlərin gəliridir (866.2 AZN). Bu, `UNKNOWN` üzvüdür, real şəhər deyil.

**4. Neçə faiz müştəri 1-dən çox sifariş verib?** (`q4_repeat_customers.sql`)

| all_customers | buyers | repeat_buyers | pct_of_all_customers | pct_of_buyers |
|---|---|---|---|---|
| 320 | 319 | 315 | 98.44 | 98.75 |

Cavab: **~98.4%** (320 müştəridən 315-i; ən azı 1 sifariş verənlərin 98.75%-i). Burada da yalnız `completed` sifarişlər sayılır, digər sorğularla eyni qaydada. Ləğv və geri qaytarılanlar sayılmır, ona görə bir müştəri yalnız ləğv/geri qaytarılmış sifarişlər veribsə, "sifariş verən" sayılmır (1 müştəri belədir: 320 → 319). Naməlum müştəri çıxarılıb. Rəqəm çox yüksəkdir, çünki 320 müştəri 2357 sifariş verib (orta ~7). Bu, uydurma məlumatın xüsusiyyəti kimi görünür.

**5. Hər kateqoriyada gəlirə görə 1-ci kitab** (`q5_top_book_per_category.sql`, `RANK() OVER (PARTITION BY category …)`)

| category | product_id | title | revenue |
|---|---|---|---|
| Biznes | P007 | Kitab 7 | 1505.0 |
| Bədii ədəbiyyat | P029 | Kitab 29 | 1232.0 |
| IT | P043 | Kitab 43 | 800.0 |
| Tarix | P038 | Kitab 38 | 2100.0 |
| Texnologiya | P022 | Kitab 22 | 1680.0 |
| Uşaq kitabları | P003 | Kitab 3 | 1144.0 |

---

Tapşırığa təxminən **2** saat sərf etdim.

AI alətindən (Claude) məlumatı araşdırmaq, pipeline skriptlərini, SQL sorğularını və testləri yazmaq, nəticələri yoxlamaq və README faylı hazırlamaq üçün istifadə etdim. Bütün kodu özüm oxuyub başa düşərək qərarları yoxladım.
