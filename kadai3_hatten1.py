from http.server import HTTPServer, BaseHTTPRequestHandler
import urllib.parse, sqlite3, sys, os, threading

DB_FILE = "School.db"

# 起動時に古いデータベースを自動で削除して上書きする
if os.path.exists(DB_FILE):
    os.remove(DB_FILE)

# データベース初期化（4テーブル作成）
try:
    cnct = sqlite3.connect(DB_FILE)
    crsr = cnct.cursor()
    crsr.execute("CREATE TABLE IF NOT EXISTS Gakusei (bango INTEGER PRIMARY KEY, namae TEXT, jyusyo TEXT, kurasu TEXT, nenrei TEXT)")
    crsr.execute("CREATE TABLE IF NOT EXISTS Seiseki (bango INTEGER PRIMARY KEY, kamoku TEXT, tensu INTEGER, FOREIGN KEY(bango) REFERENCES Gakusei(bango) ON DELETE CASCADE)")
    crsr.execute("CREATE TABLE IF NOT EXISTS Shusseki (bango INTEGER PRIMARY KEY, shusseki_nisu INTEGER, kesseki_nisu INTEGER, FOREIGN KEY(bango) REFERENCES Gakusei(bango) ON DELETE CASCADE)")
    crsr.execute("CREATE TABLE IF NOT EXISTS Shikaku (bango INTEGER PRIMARY KEY, shikaku_name TEXT, FOREIGN KEY(bango) REFERENCES Gakusei(bango) ON DELETE CASCADE)")
    cnct.commit()

    # 初期データ3件を登録
    crsr.executemany("INSERT INTO Gakusei VALUES (?,?,?,?,?)", [
        (1, "佐藤 美咲", "小山市", "情報処理科", "19"), 
        (2, "木下", "西那須野町", "経営情報科", "19"), 
        (3, "高橋", "宇都宮市", "情報ビジネス科", "20")
    ])
    crsr.executemany("INSERT INTO Seiseki VALUES (?,?,?)", [
        (1, "Pythonプログラミング", 85), 
        (2, "Webシステム開発", 98), 
        (3, "マネジメント論", 92)
    ])
    crsr.executemany("INSERT INTO Shusseki VALUES (?,?,?)", [
        (1, 45, 2), 
        (2, 46, 1), 
        (3, 50, 0)
    ])
    crsr.executemany("INSERT INTO Shikaku VALUES (?,?)", [
        (1, "ITパスポート"), 
        (2, "基本情報技術者"), 
        (3, "品質管理検定")
    ])
    cnct.commit()
except Exception as e:
    print(f"DB初期化失敗: {e}"); sys.exit()

# メメイン画面のHTMLテンプレート
HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="ja">
<head>
    <meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>学校管理システム</title>
    <style>
        :root {{ --bg-color: #121824; --card-bg: #1e293b; --text-color: #e3e8f0; --text-muted: #94a3b8; --border-color: #334155; --primary-color: #0ea5e9; --input-bg: #0f172a; --input-text: #f8fafc; --badge-bg: #1e293b; --badge-text: #38bdf8; --action-add: #10b981; --action-update: #f59e0b; --action-delete: #ef4444; }}
        body {{ margin: 0; font-family: sans-serif; background: var(--bg-color); color: var(--text-color); padding: 20px; }}
        .container {{ max-width: 600px; margin: 0 auto; }}
        h1 {{ color: var(--primary-color); font-size: 24px; margin-bottom: 10px; text-align: center; }}
        .card {{ background: var(--card-bg); padding: 20px; margin-bottom: 20px; border-radius: 12px; border: 1px solid var(--border-color); }}
        h3 {{ margin: 0 0 15px 0; border-bottom: 2px solid var(--border-color); padding-bottom: 8px; font-size: 18px; }}
        .mode-group {{ display: flex; justify-content: space-around; background: var(--bg-color); padding: 6px; border-radius: 8px; margin-bottom: 15px; border: 1px solid var(--border-color); }}
        .mode-label {{ display: flex; align-items: center; gap: 6px; font-weight: bold; font-size: 14px; cursor: pointer; padding: 6px 12px; }}
        .form-group {{ margin-bottom: 14px; }}
        label {{ display: block; margin-bottom: 6px; font-weight: bold; color: var(--text-muted); font-size: 13px; }}
        input {{ width: 100%; padding: 10px; box-sizing: border-box; border: 1px solid var(--border-color); border-radius: 6px; background: var(--input-bg); color: var(--input-text); font-size: 15px; }}
        .btn {{ color: white; padding: 12px; border: none; border-radius: 6px; cursor: pointer; width: 100%; font-size: 15px; font-weight: bold; margin-top: 10px; }}
        .student-item {{ border-bottom: 1px solid var(--border-color); padding: 15px 0; }} .student-item:last-child {{ border-bottom: none; }}
        .student-header {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }}
        .student-name {{ color: var(--primary-color); font-weight: bold; font-size: 17px; }}
        .student-bango {{ background: var(--badge-bg); color: var(--badge-text); padding: 2px 8px; border-radius: 12px; font-size: 12px; font-weight: bold; }}
        .grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 5px; font-size: 14px; background: var(--bg-color); padding: 10px; border-radius: 6px; }}
        .sec-title {{ grid-column: span 2; font-weight: bold; color: var(--primary-color); border-bottom: 1px dashed var(--border-color); margin-top: 5px; }}
        .err, .ok {{ font-weight: bold; padding: 10px; border-radius: 6px; margin-bottom: 15px; border: 1px solid; }}
        .err {{ color: #ef4444; background: rgba(239,68,68,0.1); border-color: #ef4444; }}
        .ok {{ color: #10b981; background: rgba(16,185,129,0.1); border-color: #10b981; }}
        #m-add:checked ~ #f-card .lbl-b::after {{ content: "挿入位置 (空欄なら最後尾):"; }}
        #m-add:checked ~ #f-card .btn {{ background: var(--action-add); }}
        #m-add:checked ~ #f-card .btn::after {{ content: "新規登録・連携する"; }}
        #m-update:checked ~ #f-card .lbl-b::after {{ content: "操作対象の番号 (必須):"; }}
        #m-update:checked ~ #f-card .btn {{ background: var(--action-update); }}
        #m-update:checked ~ #f-card .btn::after {{ content: "全データを更新する"; }}
        #m-delete:checked ~ #f-card .lbl-b::after {{ content: "操作対象の番号 (必須):"; }}
        #m-delete:checked ~ #f-card .btn {{ background: var(--action-delete); }}
        #m-delete:checked ~ #f-card .btn::after {{ content: "データを削除する"; }}
        #m-delete:checked ~ #f-card .h-del {{ display: none; }}
        .hid {{ display: none; }}
        .shutdown-box {{ text-align: center; margin-bottom: 20px; font-size: 14px; }}
        .shutdown-link {{ display: block; color: #ef4444; text-decoration: none; font-weight: bold; border: 1px solid #ef4444; padding: 10px; border-radius: 8px; background: rgba(239,68,68,0.08); cursor: pointer; }}
    </style>
    <script>function chgAct(a){{document.getElementById('s-form').action=a;}}</script>
</head>
<body>
    <div class="container">
        <div class="shutdown-box">
            <a href="/end" class="shutdown-link">❌ システムを終了してコードに戻る</a>
        </div>

        <h1>学校管理システム</h1>
        {msg}
        <input type="radio" name="m-grp" id="m-add" class="hid" checked onclick="chgAct('/add')">
        <input type="radio" name="m-grp" id="m-update" class="hid" onclick="chgAct('/update')">
        <input type="radio" name="m-grp" id="m-delete" class="hid" onclick="chgAct('/delete')">
        <div class="card" id="f-card">
            <h3>データ操作</h3>
            <div class="mode-group">
                <label class="mode-label"><input type="radio" name="d" checked onclick="document.getElementById('m-add').click()"> 追加</label>
                <label class="mode-label"><input type="radio" name="d" onclick="document.getElementById('m-update').click()"> 更新</label>
                <label class="mode-label"><input type="radio" name="d" onclick="document.getElementById('m-delete').click()"> 削除</label>
            </div>
            <form id="s-form" action="/add" method="POST">
                <div class="form-group"><label class="lbl-b"></label><input type="number" name="bango"></div>
                <div class="form-group h-del"><label>名前 (必須):</label><input type="text" name="namae"></div>
                <div class="form-group h-del"><label>住所:</label><input type="text" name="jyusyo"></div>
                <div class="form-group h-del"><label>クラス:</label><input type="text" name="kurasu"></div>
                <div class="form-group h-del"><label>年齢:</label><input type="number" name="nenrei"></div>
                <div class="form-group h-del" style="color:var(--primary-color); font-weight:bold; border-top:1px dashed var(--border-color); padding-top:10px;">連携情報</div>
                <div class="form-group h-del"><label>履修科目名:</label><input type="text" name="kamoku"></div>
                <div class="form-group h-del"><label>試験点数 (0-100):</label><input type="number" name="tensu" min="0" max="100"></div>
                <div class="form-group h-del"><label>出席日数:</label><input type="number" name="shusseki" min="0"></div>
                <div class="form-group h-del"><label>欠席日数:</label><input type="number" name="kesseki" min="0"></div>
                <div class="form-group h-del"><label>保有資格:</label><input type="text" name="shikaku"></div>
                <button type="submit" class="btn"></button>
            </form>
        </div>
        <div class="card"><h3>登録学生一覧</h3>{list}</div>
    </div>
</body>
</html>"""

class RadioStudentWebHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        # 終了リンク（/end）にアクセスが来たら処理
        if self.path == "/end":
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            
            # 安全にブラウザの履歴を戻して、エディタに強制送還するHTML（エラー回避版）
            close_html = "<!DOCTYPE html><html lang='ja'><head><meta charset='UTF-8'><title>終了中</title><script>window.onload=function(){{history.go(-2);}};</script></head><body style='background:#121824;color:#e3e8f0;text-align:center;padding-top:100px;'><h2>サーバーを停止しました</h2><p>コード画面に戻ります...</p></body></html>"
            self.wfile.write(close_html.encode("utf-8"))
            
            print("\n[システム] 終了ボタンが押されました。安全に終了します。")
            cnct.close()
            # サーバー停止処理を別スレッドで走らせる
            threading.Thread(target=self.server.shutdown).start()
            return

        self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers()
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        msg = f'<div class="err">エラー: {q["error"][0]}</div>' if "error" in q else (f'<div class="ok">成功: {q["success"][0]}</div>' if "success" in q else "")
        
        cur = cnct.cursor()
        cur.execute("SELECT g.bango, g.namae, g.jyusyo, g.kurasu, g.nenrei, s.kamoku, s.tensu, att.shusseki_nisu, att.kesseki_nisu, sh.shikaku_name FROM Gakusei g LEFT JOIN Seiseki s ON g.bango = s.bango LEFT JOIN Shusseki att ON g.bango = att.bango LEFT JOIN Shikaku sh ON g.bango = sh.bango ORDER BY g.bango ASC")
        rows = cur.fetchall()
        
        list_html = "<p>登録学生はいません。</p>" if not rows else ""
        for r in rows:
            b, name, j, k, n, kamoku, tensu, shusseki, kesseki, shikaku = r
            hyoka = "未登録" if tensu is None else (f"{tensu}点 (秀)" if tensu>=90 else (f"{tensu}点 (優)" if tensu>=80 else (f"{tensu}点 (良)" if tensu>=70 else (f"{tensu}点 (可)" if tensu>=60 else f"{tensu}点 (不可)"))))
            rate_str, alert = "未登録", ""
            if shusseki is not None and kesseki is not None and (shusseki+kesseki)>0:
                rate = (shusseki/(shusseki+kesseki))*100
                rate_str = f"{rate:.1f} % ({shusseki}日 / 総{shusseki+kesseki}日)"
                if rate < 80: alert = " <span style='color:#ef4444; font-weight:bold;'>出席率警告</span>"
            
            list_html += f'<div class="student-item"><div class="student-header"><span class="student-name">{name}</span><span class="student-bango">番号: {b}</span></div><div class="grid"><div class="sec-title">プロフィール</div><div>[住所] {j or "未設定"}</div><div>[クラス] {k or "未設定"}</div><div>[年齢] {n or "-"} 歳</div><div class="sec-title">成績テーブル</div><div>[科目] {kamoku or "未登録"}</div><div>[評価] {hyoka}</div><div class="sec-title">出席テーブル</div><div style="grid-column:span 2;">[出席率] {rate_str}{alert}</div><div class="sec-title">資格テーブル</div><div style="grid-column:span 2;">[資格] {shikaku or "特になし"}</div></div></div>'
            
        self.wfile.write(HTML_TEMPLATE.format(list=list_html, msg=msg).encode("utf-8"))

    def do_POST(self):
        p = urllib.parse.parse_qs(self.rfile.read(int(self.headers['Content-Length'])).decode('utf-8'))
        b_str, name, j, k, n = [p.get(k, [""])[0].strip() for k in ["bango", "namae", "jyusyo", "kurasu", "nenrei"]]
        kamoku, t_str, s_str, ke_str, shikaku = [p.get(k, [""])[0].strip() for k in ["kamoku", "tensu", "shusseki", "kesseki", "shikaku"]]
        cur, r_param = cnct.cursor(), ""
        try:
            if self.path == "/add":
                if not name: raise ValueError("名前は必須入力です。")
                cur.execute("SELECT bango FROM Gakusei ORDER BY bango ASC")
                exist = [r[0] for r in cur.fetchall()]
                target = 1 if not exist else (int(b_str) if b_str else exist[-1] + 1)
                
                if target in exist:
                    for t in ["Gakusei", "Seiseki", "Shusseki", "Shikaku"]:
                        cur.execute(f"UPDATE {t} SET bango = -(bango + 1) WHERE bango >= ?", (target,))
                        cur.execute(f"UPDATE {t} SET bango = -bango WHERE bango < 0")
                        
                cur.execute("INSERT INTO Gakusei VALUES (?,?,?,?,?)", (target, name, j, k, n))
                if kamoku or t_str: cur.execute("INSERT INTO Seiseki VALUES (?,?,?)", (target, kamoku, int(t_str) if t_str else 0))
                if s_str or ke_str: cur.execute("INSERT OR REPLACE INTO Shusseki VALUES (?,?,?)", (target, int(s_str) if s_str else 0, int(ke_str) if ke_str else 0))
                if shikaku: cur.execute("INSERT INTO Shikaku VALUES (?,?)", (target, shikaku))
                cnct.commit(); r_param = f"success={urllib.parse.quote(f'「{name}」さんを番号{target}で登録しました。')}"
            elif self.path == "/update":
                if not b_str: raise ValueError("対象の学生番号は必須です。")
                target = int(b_str)
                cur.execute("SELECT bango FROM Gakusei WHERE bango = ?", (target,))
                if not cur.fetchone(): raise ValueError(f"学生番号 {target} は存在しません。")
                if name: cur.execute("UPDATE Gakusei SET namae=?, jyusyo=?, kurasu=?, nenrei=? WHERE bango=?", (name, j, k, n, target))
                if kamoku or t_str: cur.execute("INSERT OR REPLACE INTO Seiseki VALUES (?,?,?)", (target, kamoku, int(t_str) if t_str else 0))
                if s_str or ke_str: cur.execute("INSERT OR REPLACE INTO Shusseki VALUES (?,?,?)", (target, int(s_str) if s_str else 0, int(ke_str) if ke_str else 0))
                if shikaku: cur.execute("INSERT OR REPLACE INTO Shikaku VALUES (?,?)", (target, shikaku))
                cnct.commit(); r_param = f"success={urllib.parse.quote(f'番号 {target} のデータを更新しました。')}"
            elif self.path == "/delete":
                if not b_str: raise ValueError("対象の学生番号は必須です。")
                target = int(b_str)
                for t in ["Gakusei", "Seiseki", "Shusseki", "Shikaku"]: cur.execute(f"DELETE FROM {t} WHERE bango = ?", (target,))
                for t in ["Gakusei", "Seiseki", "Shusseki", "Shikaku"]: cur.execute(f"UPDATE {t} SET bango = bango - 1 WHERE bango > ?", (target,))
                cnct.commit(); r_param = f"success={urllib.parse.quote(f'番号 {target} のデータを削除しました。')}"
        except Exception as msg: r_param = f"error={urllib.parse.quote(str(msg))}"
        self.send_response(303); self.send_header("Location", "/?" + r_param); self.end_headers()

def main():
    port = 8080
    print("=" * 40 + f"\n学校管理システムを起動しました\nアクセスURL: http://localhost:{port}/\n" + "=" * 40)
    server = HTTPServer(('', port), RadioStudentWebHandler)
    try: server.serve_forever()
    except KeyboardInterrupt: print("\nサーバーを停止しました。")

if __name__ == "__main__": main()
