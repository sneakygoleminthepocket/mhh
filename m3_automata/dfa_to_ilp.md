# Task 3.3 — DFA to ILP

## Cách chạy

Chạy từ thư mục gốc, sau khi cài `requirements.txt`:

```powershell
python -X utf8 run_all.py --seed 2035395110 --stage m3 --time-limit 120
python -X utf8 -m unittest m3_automata.test_dfa_to_ilp -v
```

Seed trên là giá trị trong `data/seed.txt`. `-X utf8` giúp terminal Windows
in được thông báo tiếng Việt của M2.

Khi nhận DFA đã tối giản từ Task 3.2B:

```powershell
python -X utf8 run_all.py --seed 2035395110 --stage m3 --dfa m3_automata/dfa_minimized.json --time-limit 120
```

File JSON dùng schema `states`, `alphabet`, `start`, `accepting`, `transitions`,
giống các DFA hiện có. Tên file và tên trạng thái không bị cố định trong bộ chuyển.
Nếu không truyền `--dfa`, chương trình tìm `dfa_minimized.json`; nếu chưa có,
nó dùng `dfa_night_rest.json` để thử một luật đang có.
Chương trình không tự ghép/tối giản máy và không coi tên file là bằng chứng tối giản.
Kết quả với một DFA đơn lẻ CHƯA phải kết quả cuối của M3 với cả ba luật.

## Ba file chính

- `dfa_to_ilp.py`: nối phân công theo ca với ký hiệu theo ngày, tạo luồng DFA.
- `compare_m2.py`: chạy M2 trước/sau trên cùng dữ liệu và cùng danh sách bận.
- `test_dfa_to_ilp.py`: kiểm tra mã hóa, luồng, và việc solver thực sự tuân thủ DFA.

`m2_ilp/solver.py` nhận thêm `dfa`, `fixed_sessions`, `dfa_days` tùy chọn.
Không truyền `dfa` thì không thêm ràng buộc thời gian.

## Từ ca thi sang ký hiệu ngày

Giữ nguyên quy ước Task 3.1A:

- Trước 12:00: M; từ 12:00 đến trước 18:00: A; từ 18:00: N.
- Mỗi ngày lịch, kể cả ngày không thi, có đúng một ký hiệu.
- Mã số: nghỉ = 0, M = 1, A = 2, N = 3.
- Nhiều ca trong ngày: lấy loại muộn nhất, N > A > M.
- Tính cả nhiệm vụ Thư ký/Trưởng HĐ được giữ cố định, kể cả ca không cần CBCT.
- Người chỉ có nhiệm vụ cố định cũng phải qua DFA, dù không có biến phân công CBCT.

Biến ngày `y[i,d]` bằng giá trị lớn nhất trong các `rank[j] * x[i,j]`
và giá trị nhiệm vụ cố định của ngày đó. Code dùng `AddMaxEquality` của CP-SAT.
Với hằng số dưới là 0, phép max này cũng có thể viết tuyến tính bằng các biến
chọn `z[k]`: `sum(z[k])=1`, `y>=v[k]`, `y<=v[k]+3*(1-z[k])` cho mỗi ứng viên
`v[k]` trong [0,3]. CP-SAT xử lý phép max; không có tích giữa hai biến quyết định.

Đây là chuỗi LOẠI NGÀY, không phải danh sách tất cả ca. Ví dụ M và A trong cùng
ngày được mã hóa A; bộ đếm M/A trên chuỗi đếm ngày theo quy ước này, không đếm
toàn bộ lượt phân công. Không tự thay đổi quy ước này trong 3.3.

## DFA thành luồng phân lớp (layered flow)

Gọi `T` là số ngày, `Q` là tập trạng thái, `delta(q,a)` là trạng thái đến khi
đọc ký hiệu `a` tại `q`. Mỗi người có một bản sao của luồng sau:

1. Tạo T+1 lớp: trước ngày 1, sau ngày 1, ..., sau ngày T.
2. Mỗi ngày d và mỗi cạnh DFA `(q,a,delta(q,a))` có biến nhị phân `f[d,q,a]`.
3. Lớp đầu có một đơn vị luồng tại trạng thái bắt đầu; trạng thái khác bằng 0.
4. Tại mỗi trạng thái, tổng luồng đi ra bằng tổng luồng đi vào từ ngày trước.
5. Nối ký hiệu ngày: `y[i,d] = sum(rank[a] * f[d,q,a])`.
6. Sau ngày T, tổng luồng vào các trạng thái chấp nhận bằng 1.

Tất cả ràng buộc luồng là tuyến tính với biến 0/1. Vì chỉ có một đơn vị luồng,
mỗi lớp chọn đúng một cạnh. Bảo toàn luồng bắt buộc các cạnh nối liền nhau,
nên chúng tạo đúng một đường đi của DFA, bắt đầu đúng chỗ và kết thúc ở
trạng thái chấp nhận. Ngược lại, mỗi chuỗi được DFA chấp nhận tạo được một
luồng hợp lệ bằng cách đặt các cạnh trên đường đi bằng 1.

Số biến cạnh là `people * T * |Q| * |alphabet|`. Máy tối giản từ 3.2B giúp
giảm số biến; 3.3 vẫn nhận được DFA chưa tối giản để kiểm thử.
Code bỏ qua cạnh/trạng thái không còn đường đến chấp nhận trong số ngày còn lại;
vì vậy số biến thực tế có thể nhỏ hơn giới hạn trên này.

## So sánh và kiểm tra

Runner tự đọc CSV gốc, gọi tiền xử lý M2 vào file tạm, và trích tham số lại.
Không cần tự chạy `parameters.py`, không sửa `parameters_result.json` hay
`processed_data.csv` đã có.

Để giữ cùng bài toán, runner dùng các kịch bản bận 60%, 20%, 10% hiện có của
M2 cho đến khi M2 không báo INFEASIBLE. Sau đó đóng băng danh sách bận cho lần
chạy có DFA. KHÔNG giảm tỉ lệ bận để làm cho kết quả sau DFA thành công.
Lịch bận này vẫn là giả lập của M2, không phải availability cá nhân quan sát được.

Hai lần chạy dùng cùng mục tiêu, ngưỡng tải, trọng số và nhiệm vụ cố định.
Lịch M2 trước được dùng làm gợi ý cho lần sau; solver vẫn được đổi mọi phân công.
Dùng một worker và seed của nhóm; dùng gap 0 để không nhầm trạng thái OPTIMAL
với dừng sớm trong dung sai. Nếu hết giờ, FEASIBLE chỉ là lịch hợp lệ,
UNKNOWN là chưa tìm được lời giải, INFEASIBLE là đã chứng minh không có lời giải.
Không có nghiệm sau DFA cũng là một kết quả cần báo cáo, không phải lý do
tự sửa các luật hoặc mô phỏng lại dữ liệu.

Đầu ra được tạo lại mỗi lần chạy:

- `task_3_3_comparison.json`: điểm, cận dưới mục tiêu, max load, độ lệch chuẩn,
  phạt, kiểm tra luật cứng, chuỗi lịch và kết quả DFA trước/sau.
- `task_3_3_before.csv`, `task_3_3_after.csv`: bảng phân công nếu có nghiệm.
  Nếu lần chạy mới không có nghiệm thì xóa file lịch cũ tương ứng, tránh nhầm kết quả.

Sau khi giải, code mã hóa lại từ các cặp phân công (độc lập với biến ngày),
so sánh với biến ngày của solver và đọc lại từng chuỗi bằng DFA để xác nhận.
