# Nạp dữ liệu MySQL (giảng viên + chương trình K13)

Hướng dẫn này giúp bạn có đầy đủ dữ liệu MySQL của dự án trên máy mình, gồm:

- **Dữ liệu giảng viên** (7 bảng cũ): `Department`, `Major`, `Lecturer`, `ResearchArea`, `Project`, `LecturerResearch`, `LecturerProject`
- **Chương trình đào tạo K13** (5 bảng mới): `Course`, `Curriculum`, `CurriculumGroup`, `CurriculumCourse`, `CoursePrerequisite`

ERD: [CIT Chatbot ERD](https://claude.ai/artifact/LfMKNDj1RDSTvLEbEqN9YL)

## Thư mục `data/`

| Đường dẫn | Dùng để làm gì |
| --- | --- |
| `init.sql` | Bản chụp đầy đủ của database (cấu trúc + dữ liệu). Docker tự chạy file này khi MySQL khởi động lần đầu với volume trống |
| `migrations/001_course_tables.sql` | Tạo 5 bảng chương trình K13 trên database **đang có dữ liệu** |
| `migrations/002_project_course_fk.sql` | Nối `Project.project_code` với `Course.course_code` |
| `sources/cit_audit_k13.xlsx` | File nguồn của chương trình K13 (CIT Audit report K13) |

Script nạp file Excel nằm ở `pipeline/import_courses.py`.

> ⚠️ **Không chạy tay `init.sql` lên database đang dùng.** File này có `DROP TABLE` cho mọi bảng và sẽ xóa dữ liệu hiện có.

---

## Bước 0: Lấy code mới

```bash
git pull
```

Xem máy bạn đã có volume MySQL chưa (tìm dòng có đuôi `_mysql_data`):

```bash
docker volume ls
```

- **Chưa có** → làm **Cách A**.
- **Đã có** → làm **Cách B1** hoặc **B2**.

---

## Cách A: Máy chưa có dữ liệu (cài lần đầu)

```bash
docker compose up -d
```

MySQL tự nạp `data/init.sql`. Không cần làm gì thêm, chuyển sang phần **Kiểm tra**.

---

## Cách B1: Tạo lại riêng volume MySQL (khuyên dùng)

Dùng khi bạn **chưa tự sửa dữ liệu MySQL** trên máy mình. Mọi dữ liệu MySQL chỉ có trên máy bạn sẽ bị xóa.

```bash
docker compose stop mysql_db
```

```bash
docker compose rm -f mysql_db
```

```bash
docker volume rm <tên_volume_mysql_data>
```

```bash
docker compose up -d mysql_db
```

`<tên_volume_mysql_data>` lấy từ kết quả `docker volume ls`, có dạng `<tên-thư-mục>_mysql_data`.

> ⚠️ **Không dùng `docker compose down -v`.** Lệnh này xóa **mọi** volume, kể cả dữ liệu Qdrant (`qdrant_storage`). Khi đó phải chạy lại toàn bộ pipeline nhúng (embedding), tốn thời gian và phí OpenAI.

Đợi khoảng 30 giây cho MySQL khởi tạo xong rồi chuyển sang phần **Kiểm tra**.

---

## Cách B2: Nâng cấp tại chỗ (giữ dữ liệu hiện có)

Dùng khi bạn cần giữ dữ liệu MySQL đang có trên máy. Nên sao lưu trước bằng MySQL Workbench: *Server → Data Export*.

Kết nối Workbench tới MySQL của dự án: host `127.0.0.1`, port **`3308`**, schema `chatbot_db`.

### 1. Tạo bảng

Mở và chạy `data/migrations/001_course_tables.sql` trong Workbench. File chạy lại nhiều lần vẫn an toàn.

### 2. Tạo 2 chương trình K13

```sql
INSERT INTO Curriculum (major_id, cohort, total_credits)
VALUES (1, 'K13', 180), (2, 'K13', 180);
```

`major_id` 1 là Software Engineering, 2 là Data communications and Computer Networks. Cột `cohort` phải đúng là `K13`, vì script tìm theo giá trị này.

### 3. Nạp dữ liệu từ Excel

Cài thư viện (trong virtualenv của bạn):

```bash
pip install -r requirements.txt
```

Script chạy **trên máy bạn**, không chạy trong Docker, nên phải trỏ tới `127.0.0.1:3308` thay cho `mysql_db:3306` trong `.env`. Đặt biến môi trường **cho riêng cửa sổ cmd hiện tại** (thay `<password>` bằng mật khẩu root MySQL):

```bash
set "DATABASE_URL=mysql+pymysql://root:<password>@127.0.0.1:3308/chatbot_db?charset=utf8mb4"
```

Chạy thử trước, không ghi vào database:

```bash
python pipeline/import_courses.py "data\sources\cit_audit_k13.xlsx" --dry-run
```

Kết quả đúng:

```
Sheet PM: 105 course rows
Sheet MMT: 92 course rows
Distinct courses: 126
Groups: 26
Group-course links: 197
Prerequisite rows: 91
```

Các file CSV xem trước nằm trong `import_preview/` (đã được `.gitignore`). Nếu ổn thì chạy thật:

```bash
python pipeline/import_courses.py "data\sources\cit_audit_k13.xlsx"
```

Dòng cuối phải là `Import committed.` Toàn bộ dữ liệu được ghi trong một transaction, lỗi ở đâu thì hoàn tác hết. Chạy lại nhiều lần không sinh dòng trùng.

### 4. Nối Project với Course

Mở và chạy `data/migrations/002_project_course_fk.sql` trong Workbench. Câu `SELECT` đầu file phải trả về **0 dòng**.

---

## Kiểm tra

Chạy trong Workbench:

```sql
SELECT (SELECT COUNT(*) FROM Course)             AS course,
       (SELECT COUNT(*) FROM Curriculum)         AS curriculum,
       (SELECT COUNT(*) FROM CurriculumGroup)    AS grp,
       (SELECT COUNT(*) FROM CurriculumCourse)   AS cc,
       (SELECT COUNT(*) FROM CoursePrerequisite) AS pre,
       (SELECT COUNT(*) FROM Lecturer)           AS lecturer;
```

| course | curriculum | grp | cc | pre | lecturer |
| --- | --- | --- | --- | --- | --- |
| 126 | 2 | 26 | 197 | 91 | 23 |

---

## Lỗi thường gặp

| Lỗi | Nguyên nhân | Cách sửa |
| --- | --- | --- |
| `Can't connect to MySQL server on 'mysql_db' ... getaddrinfo failed` | `mysql_db` là tên chỉ dùng được **bên trong** Docker | Đặt `DATABASE_URL` trỏ tới `127.0.0.1:3308` như bước B2.3 |
| `Can't connect to MySQL server on '127.0.0.1'` | Container MySQL chưa chạy | `docker compose up -d mysql_db`, kiểm tra bằng `docker compose ps` |
| `No Curriculum row for major_id=..., cohort=K13` | Chưa tạo chương trình, hoặc `cohort` ghi khác `K13` | Làm lại bước B2.2 |
| `ModuleNotFoundError: No module named 'openpyxl'` | Chưa cài thư viện | `pip install -r requirements.txt` |
| Kết nối báo sai mật khẩu dù gõ đúng | Mật khẩu có ký tự đặc biệt (`@ : / # %`) | Mã hóa URL các ký tự đó, ví dụ `@` → `%40` |
| Khởi động lại Docker nhưng vẫn chỉ có 7 bảng | Volume MySQL đã có dữ liệu nên `init.sql` không chạy | Làm Cách B1 hoặc B2 |

---

## Khi file Excel K13 thay đổi (người phụ trách dữ liệu)

1. Thay file trong `data/sources/`.
2. Chạy `import_courses.py --dry-run`, soát lại CSV, rồi chạy thật.
3. Xuất lại `data/init.sql` bằng Workbench (*Server → Data Export*):
   - Bấm **Refresh**, chỉ tick schema **`chatbot_db`** (đủ 12 bảng). Không tick `sys`.
   - Chọn **Dump Structure and Data**, **Export to Self-Contained File** → `data/init.sql`.
   - Bỏ tick **Include Create Schema**.
   - Advanced Options: `set-gtid-purged` = **OFF**, `default-character-set` = **utf8mb4**, bỏ tick `dump-date`.
4. Kiểm tra file mới có đủ 12 lệnh `CREATE TABLE` rồi commit.

> Không dùng `>` trong PowerShell để ghi file dump: PowerShell 5 ghi theo UTF-16 và làm hỏng tiếng Việt.

---

## Sau khi nạp dữ liệu

Dữ liệu chương trình K13 hiện chỉ nằm trong MySQL. Việc đưa nó vào Qdrant để chatbot trả lời được là phần của **người phụ trách pipeline** (`pipeline/extract.py` → `transform.py` → `load.py`).

Quy ước dữ liệu cần biết:

- `CoursePrerequisite.option_group`: cùng số = **HOẶC**, khác số = **VÀ**.
- Ký hiệu `(HT)` trong file Excel được xử lý **giống điều kiện tiên quyết** (`kind = PREREQUISITE`).
