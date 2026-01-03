import os, json, threading, time
from flask import Flask, render_template_string, request, redirect, url_for, flash
from flask_socketio import SocketIO, emit

app = Flask(__name__)
app.secret_key = "lego_roblox_ultra_safe"
socketio = SocketIO(app, max_content_length=25 * 1024 * 1024)

# --- Database Setup (Fix Encoding) ---
USER_DB = "users.txt"
PROFILE_DB = "profiles.json"
CHAT_DB = "chat_history.json"
CLIPS_DB = "clips.json"

def get_users():
    if not os.path.exists(USER_DB): return {}
    users = {}
    with open(USER_DB, "r", encoding="utf-8") as f:
        for line in f:
            parts = line.strip().split(":")
            if len(parts) == 2: users[parts[0]] = parts[1]
    return users

def save_user_and_profile(u, p, name, bio):
    with open(USER_DB, "a", encoding="utf-8") as f: f.write(f"{u}:{p}\n")
    profiles = get_all_profiles()
    profiles[u] = {"full_name": name, "bio": bio}
    with open(PROFILE_DB, "w", encoding="utf-8") as f:
        json.dump(profiles, f, ensure_ascii=False)

def get_all_profiles():
    if not os.path.exists(PROFILE_DB): return {}
    try:
        with open(PROFILE_DB, "r", encoding="utf-8") as f: return json.load(f)
    except: return {}

def get_chat_history():
    if not os.path.exists(CHAT_DB): return []
    try:
        with open(CHAT_DB, "r", encoding="utf-8") as f: return json.load(f)
    except: return []

def save_chat(data):
    history = get_chat_history()
    history.append(data)
    with open(CHAT_DB, "w", encoding="utf-8") as f: json.dump(history[-100:], f, ensure_ascii=False)

def get_clips():
    if not os.path.exists(CLIPS_DB): return []
    try:
        with open(CLIPS_DB, "r", encoding="utf-8") as f: return json.load(f)
    except: return []

def save_clip(data):
    clips = get_clips()
    clips.insert(0, data)
    with open(CLIPS_DB, "w", encoding="utf-8") as f: json.dump(clips[:20], f, ensure_ascii=False)

# --- UI Framework (Full) ---
HTML_LAYOUT = """
<!DOCTYPE html>
<html lang="th">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
    <script src="https://cdn.tailwindcss.com"></script>
    <script src="https://cdnjs.cloudflare.com/ajax/libs/socket.io/4.0.1/socket.io.js"></script>
    <style>
        body, html { height: 100%; margin: 0; overflow: hidden; background-color: #0f172a; }
        .slide-up { transform: translateY(100%); transition: transform 0.4s ease-out; }
        .show-panel { transform: translateY(0); }
        .profile-gradient { background: linear-gradient(135deg, #6366f1 0%, #a855f7 100%); }
    </style>
</head>
<body class="flex items-center justify-center font-sans">
    {{ content | safe }}
</body>
</html>
"""

AUTH_PAGE = """
<div class="relative bg-white w-full max-w-md h-full md:h-[650px] md:rounded-[2.5rem] shadow-2xl overflow-hidden flex flex-col p-8 justify-center text-center">
    <h2 class="text-4xl font-black text-indigo-600 mb-2 italic tracking-tighter">LEGO LOGIN</h2>
    <p class="text-slate-400 mb-8 font-medium italic">"สำหรับ ม.1/2 เท่านั้น"</p>
    <form action="/login" method="POST" class="space-y-4">
        <input type="text" name="username" placeholder="Username" required class="w-full p-4 bg-slate-100 rounded-2xl outline-none border-2 border-transparent focus:border-indigo-500 transition text-black">
        <input type="password" name="password" placeholder="Password" required class="w-full p-4 bg-slate-100 rounded-2xl outline-none border-2 border-transparent focus:border-indigo-500 transition text-black">
        <button type="submit" class="w-full profile-gradient text-white font-bold py-4 rounded-2xl shadow-lg active:scale-95 transition">เข้าสู่ระบบ</button>
    </form>
    <button onclick="toggleReg(true)" class="mt-8 text-indigo-600 font-bold hover:underline">สมัครสมาชิกใหม่</button>
    
    <div id="regPanel" class="absolute inset-0 profile-gradient slide-up z-50 p-8 flex flex-col text-left">
        <button onclick="toggleReg(false)" class="text-white/70 mb-6 font-bold">← กลับ</button>
        <h2 class="text-3xl font-black text-white italic mb-4">REGISTER</h2>
        <form action="/register" method="POST" class="space-y-3">
            <input type="text" name="username" placeholder="ตั้งไอดี" required class="w-full p-4 bg-white/10 border border-white/20 rounded-2xl text-white outline-none">
            <input type="password" name="password" placeholder="ตั้งรหัสผ่าน" required class="w-full p-4 bg-white/10 border border-white/20 rounded-2xl text-white outline-none">
            <input type="text" name="full_name" placeholder="ชื่อเล่น" class="w-full p-4 bg-white/10 border border-white/20 rounded-2xl text-white outline-none">
            <textarea name="bio" placeholder="แนะนำตัว" class="w-full p-4 bg-white/10 border border-white/20 rounded-2xl text-white outline-none" rows="2"></textarea>
            <button type="submit" class="w-full bg-white text-indigo-600 font-bold py-4 rounded-2xl mt-4">ยืนยันสมัคร</button>
        </form>
    </div>
</div>
<script>function toggleReg(s){document.getElementById('regPanel').classList.toggle('show-panel', s);}</script>
"""

FEED_PAGE = """
<div class="bg-white w-full max-w-md h-full md:h-[750px] md:rounded-[3rem] shadow-2xl overflow-hidden flex flex-col">
    <div class="profile-gradient p-5 flex justify-between items-center text-white z-30">
        <div class="flex items-center space-x-3"><div class="w-10 h-10 bg-white/20 rounded-xl flex items-center justify-center font-black">@</div><p class="font-bold">@{{ username }}</p></div>
        <a href="/" class="text-xs bg-black/20 px-3 py-1.5 rounded-full font-bold">LOGOUT</a>
    </div>
    <div id="main_content" class="flex-1 overflow-hidden flex flex-col bg-slate-50"></div>
    <div class="bg-white border-t border-slate-100 flex justify-around items-center p-3 z-30 shadow-inner">
        <button onclick="loadContent('chat')" class="flex flex-col items-center flex-1 py-1"><span class="text-2xl">💬</span><span class="text-[10px] font-black text-slate-400">CHAT</span></button>
        <button onclick="loadContent('clips')" class="flex flex-col items-center flex-1 py-1"><span class="text-2xl">🎬</span><span class="text-[10px] font-black text-slate-400">CLIPS</span></button>
    </div>
</div>
<script>
    var socket = io(); var myName = "{{ username }}";
    var clipsHistory = {{ clips_history | safe }}; var chatHistory = {{ chat_history | safe }};
    
    socket.on('user_banned_broadcast', function(data) {
        if (myName.toLowerCase() === data.target.toLowerCase()) {
            let timeLeft = 60;
            document.body.innerHTML = `<div class="fixed inset-0 bg-red-900 flex flex-col items-center justify-center z-[10000] text-center p-6 text-white"><div class="text-7xl mb-6">🚫</div><h1 class="text-3xl font-black mb-2">BANNED!</h1><div class="text-6xl font-mono font-bold bg-black/30 px-6 py-4 rounded-3xl my-6" id="timer">01:00</div><p class="text-red-200">คุณถูกแบนโดยแอดมิน 1 นาที</p></div>`;
            const countdown = setInterval(() => {
                timeLeft--;
                let m = Math.floor(timeLeft / 60); let s = timeLeft % 60;
                document.getElementById('timer').innerText = `${m.toString().padStart(2,'0')}:${s.toString().padStart(2,'0')}`;
                if (timeLeft <= 0) { clearInterval(countdown); location.reload(); }
            }, 1000);
            socket.disconnect();
        }
    });

    socket.on('server_announcement', d => {
        const div = document.createElement('div');
        div.className = "fixed top-20 left-1/2 -translate-x-1/2 z-[100] bg-yellow-400 text-black px-6 py-3 rounded-2xl font-black shadow-2xl border-2 border-black animate-bounce text-sm";
        div.innerHTML = `📢 ${d.msg}`; document.body.appendChild(div);
        setTimeout(() => div.remove(), 5000);
    });

    socket.on('server_shutdown', d => { document.body.innerHTML = '<div class="fixed inset-0 bg-slate-900 flex flex-col items-center justify-center text-white z-[9999]"><h1>⚠️ SERVER CLOSED</h1></div>'; socket.disconnect(); });

    function loadChatPage() {
        let h = `<div id="chat_scroll" class="flex-1 overflow-y-auto p-4 space-y-4"><div id="message_list" class="space-y-4"></div></div><div class="p-3 bg-white border-t flex space-x-2"><input id="msg_i" class="flex-1 bg-slate-100 p-3 rounded-xl outline-none text-black" placeholder="พิมพ์..."><button onclick="sendMsg()" class="profile-gradient text-white px-5 rounded-xl font-bold">ส่ง</button></div>`;
        document.getElementById('main_content').innerHTML = h;
        chatHistory.forEach(d => appendMessage(d));
        document.getElementById('chat_scroll').scrollTop = 99999;
    }

    function appendMessage(d) {
        const list = document.getElementById('message_list'); if(!list) return;
        let isMe = d.user === myName;
        list.insertAdjacentHTML('beforeend', `<div class="flex flex-col ${isMe ? 'items-end' : 'items-start'}"><span class="text-[9px] text-slate-400 mb-1 px-2">@${d.user}</span><div class="${isMe ? 'profile-gradient text-white rounded-tr-none' : 'bg-slate-200 text-slate-700 rounded-tl-none'} p-3 rounded-2xl max-w-[85%] shadow-sm text-sm">${d.msg}</div></div>`);
    }

    function loadClipsPage() {
        let h = `<div class="flex-1 overflow-y-auto p-4 space-y-6"><div class="bg-indigo-50 p-6 rounded-[2rem] border-2 border-dashed border-indigo-200 text-center cursor-pointer mb-4" onclick="document.getElementById('c_f').click()">📤 <span class="text-indigo-600 font-black">อัปโหลดคลิป</span><input type="file" id="c_f" class="hidden" accept="video/*" onchange="upClip(this)"></div><div id="clip_list" class="space-y-6 pb-10"></div></div>`;
        document.getElementById('main_content').innerHTML = h;
        const list = document.getElementById('clip_list');
        clipsHistory.forEach(d => {
            list.insertAdjacentHTML('beforeend', `<div class="bg-white rounded-[2rem] shadow-xl overflow-hidden border border-slate-100"><video controls src="${d.file}" class="w-full bg-black aspect-video"></video><div class="p-4"><p class="text-xs font-bold text-indigo-500">@${d.user}</p><p class="text-sm">${d.cap || ''}</p></div></div>`);
        });
    }

    function loadContent(t) { if(t==='chat') loadChatPage(); else loadClipsPage(); }
    function sendMsg() { var i=document.getElementById("msg_i"); if(i.value.trim()!="") { socket.emit('send_msg',{user:myName, msg:i.value}); i.value=""; } }
    function upClip(input) { const f = input.files[0]; if(f) { const r = new FileReader(); r.onload = e => { const c = prompt("คำบรรยาย:"); socket.emit('upload_clip',{user:myName, file:e.target.result, cap:c}); }; r.readAsDataURL(f); } }

    socket.on('receive_msg', d => { chatHistory.push(d); appendMessage(d); if(document.getElementById('chat_scroll')) document.getElementById('chat_scroll').scrollTop = 99999; });
    socket.on('new_clip', d => { clipsHistory.unshift(d); if(document.getElementById('clip_list')) loadClipsPage(); });

    window.onload = () => loadContent('chat');
</script>
"""

@app.route('/')
def home(): return render_template_string(HTML_LAYOUT, content=AUTH_PAGE)

@app.route('/register', methods=['POST'])
def do_register():
    u, p, n, b = request.form.get('username'), request.form.get('password'), request.form.get('full_name'), request.form.get('bio')
    if u in get_users(): return redirect('/')
    save_user_and_profile(u, p, n, b); return redirect('/')

@app.route('/login', methods=['POST'])
def do_login():
    u, p = request.form.get('username'), request.form.get('password')
    users = get_users()
    if u in users and users[u] == p:
        return render_template_string(HTML_LAYOUT, content=render_template_string(FEED_PAGE, username=u, chat_history=json.dumps(get_chat_history()), clips_history=json.dumps(get_clips())))
    return redirect('/')

@socketio.on('send_msg')
def handle_msg(data):
    print(f"\n[CHAT] @{data['user']}: {data['msg']}\n[ADMIN]> ", end="") # แจ้งแชทเข้าใน Terminal แบบไม่ขวางการพิมพ์
    save_chat(data)
    emit('receive_msg', data, broadcast=True)

@socketio.on('upload_clip')
def handle_clip(data):
    print(f"\n[VIDEO] @{data['user']} อัปโหลดคลิปใหม่!\n[ADMIN]> ", end="")
    save_clip(data)
    emit('new_clip', data, broadcast=True)

def terminal_control():
    print("\n" + "="*40 + "\n  ADMIN SYSTEM: READY\n" + "="*40)
    while True:
        cmd = input("[ADMIN]> ").strip()
        if not cmd: continue
        if cmd.lower() == 'users':
            users = get_users()
            print("\n--- รายชื่อผู้ใช้ ---")
            for i, u in enumerate(users.keys(), 1): print(f"{i}. @{u}")
            print("------------------")
        elif cmd.lower() == 'off':
            socketio.emit('server_shutdown', {'msg': 'CLOSED'}); time.sleep(1); os._exit(0)
        elif cmd.lower().startswith('ban '):
            target = cmd[4:].strip()
            print(f"[!] BANNED @{target} 1 MINUTE")
            socketio.emit('user_banned_broadcast', {'target': target})
        else:
            socketio.emit('server_announcement', {'msg': cmd})

if __name__ == '__main__':
    # ตรวจสอบไฟล์ DB เบื้องต้นป้องกันบัค File Not Found
    for f in [USER_DB, PROFILE_DB, CHAT_DB, CLIPS_DB]:
        if not os.path.exists(f): 
            with open(f, "w", encoding="utf-8") as file: file.write("[]" if ".json" in f else "")
    
    threading.Thread(target=terminal_control, daemon=True).start()
    socketio.run(app, host='0.0.0.0', port=9999, debug=True, use_reloader=False)
