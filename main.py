
import json
import uuid
from datetime import datetime, date
from pyodide.ffi import create_proxy
from js import localStorage, document, window

# Constants
DAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
COLORS = ["#2563eb", "#ef4444", "#10b981", "#f59e0b", "#8b5cf6", "#ec4899", "#06b6d4", "#1e293b"]

class State:
    def __init__(self):
        self.subjects = self.load("py_subjects", [])
        self.schedule = self.load("py_schedule", [])
        self.attendance = self.load("py_attendance", [])
        self.active_tab = "dash"

    def load(self, key, default):
        try:
            data = localStorage.getItem(key)
            return json.loads(data) if data else default
        except Exception:
            return default

    def save(self):
        localStorage.setItem("py_subjects", json.dumps(self.subjects))
        localStorage.setItem("py_schedule", json.dumps(self.schedule))
        localStorage.setItem("py_attendance", json.dumps(self.attendance))

# Global state
state = State()

# Persistent proxy storage to prevent GC
if not hasattr(window, "_py_proxies"):
    window._py_proxies = []

def get_subject(sid):
    return next((s for s in state.subjects if s['id'] == sid), None)

def calc_stats(sid):
    sub = get_subject(sid)
    if not sub: return None
    
    theory_sched_ids = [s['id'] for s in state.schedule if s['subject_id'] == sid and s.get('type') == 'Theory']
    prac_sched_ids = [s['id'] for s in state.schedule if s['subject_id'] == sid and s.get('type') == 'Practical']
    all_sched_ids = theory_sched_ids + prac_sched_ids
    
    relevant = [a for a in state.attendance if a['sched_id'] in all_sched_ids and a.get('status') != 'Cancelled']
    
    t_pres = len([a for a in relevant if a['sched_id'] in theory_sched_ids and a['status'] == 'Present'])
    t_tot = len([a for a in relevant if a['sched_id'] in theory_sched_ids])
    
    p_pres = len([a for a in relevant if a['sched_id'] in prac_sched_ids and a['status'] == 'Present'])
    p_tot = len([a for a in relevant if a['sched_id'] in prac_sched_ids])
    
    total_pres = t_pres + p_pres
    total_conducted = t_tot + p_tot
    perc = (total_pres / total_conducted * 100) if total_conducted > 0 else 0
    
    return {
        "theory": f"{t_pres}/{t_tot}",
        "practical": f"{p_pres}/{p_tot}",
        "percentage": round(perc, 1),
        "total": total_conducted,
        "is_safe": perc >= sub.get('target', 75)
    }

def render_dashboard():
    container = document.getElementById("subject-cards-container")
    if not container: return
    container.innerHTML = ""
    
    if not state.subjects:
        container.innerHTML = """
            <div class='col-span-full py-20 text-center flex flex-col items-center justify-center bg-white rounded-[2rem] border border-dashed border-slate-200'>
                <div class='w-16 h-16 bg-slate-50 text-slate-300 rounded-full flex items-center justify-center mb-4'>
                    <svg class='w-8 h-8' fill='none' stroke='currentColor' viewBox='0 0 24 24'><path stroke-linecap='round' stroke-linejoin='round' stroke-width='2' d='M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253'></path></svg>
                </div>
                <h3 class='text-lg font-bold text-slate-800'>No Subjects Yet</h3>
                <p class='text-slate-500 max-w-xs mx-auto text-sm mt-1 mb-6'>First, add the subjects you want to track.</p>
                <button id="btn-dash-to-subs" class="bg-slate-900 text-white px-6 py-2.5 rounded-xl font-bold text-sm">Add Your First Subject</button>
            </div>
        """
        btn = document.getElementById("btn-dash-to-subs")
        if btn:
            def go_to_subs(e): navigate("subs")
            p = create_proxy(go_to_subs)
            window._py_proxies.append(p)
            btn.addEventListener("click", p)
        
        document.getElementById("overall-percentage").innerText = "0%"
        return

    total_perc_sum = 0
    valid_count = 0
    for sub in state.subjects:
        stats = calc_stats(sub['id'])
        if not stats: continue
        valid_count += 1
        total_perc_sum += stats['percentage']
        color = sub.get('color', COLORS[0])
        safe_class = "text-green-600 bg-green-50" if stats['is_safe'] else "text-red-600 bg-red-50"
        card = document.createElement("div")
        card.className = "bg-white p-6 rounded-[2rem] border border-slate-200 shadow-sm hover:shadow-xl transition-all duration-300"
        card.innerHTML = f"""
            <div class="flex justify-between items-start mb-6">
                <div class="w-12 h-12 rounded-2xl flex items-center justify-center text-white font-bold text-xl shadow-lg" style="background-color: {color}">
                    {sub['name'][0].upper()}
                </div>
                <span class="text-[10px] font-black px-2.5 py-1 rounded-full uppercase tracking-widest {safe_class}">
                    {sub['target']}% Goal
                </span>
            </div>
            <h3 class="text-xl font-bold text-slate-800 mb-2 truncate">{sub['name']}</h3>
            <div class="flex items-baseline gap-2 mb-5">
                <span class="text-4xl font-black text-slate-900">{stats['percentage']}%</span>
            </div>
            <div class="w-full bg-slate-100 h-2.5 rounded-full overflow-hidden mb-6">
                <div class="h-full" style="width: {stats['percentage']}%; background-color: {color}"></div>
            </div>
            <div class="grid grid-cols-2 gap-3">
                <div class="bg-slate-50 p-3 rounded-2xl">
                    <p class="text-[9px] font-bold text-slate-400 uppercase mb-1">Theory</p>
                    <p class="text-sm font-bold text-slate-800">{stats['theory']}</p>
                </div>
                <div class="bg-slate-50 p-3 rounded-2xl">
                    <p class="text-[9px] font-bold text-slate-400 uppercase mb-1">Practical</p>
                    <p class="text-sm font-bold text-slate-800">{stats['practical']}</p>
                </div>
            </div>
        """
        container.appendChild(card)
    
    overall = round(total_perc_sum / valid_count, 1) if valid_count > 0 else 0
    document.getElementById("overall-percentage").innerText = f"{overall}%"

def render_tracker():
    container = document.getElementById("daily-sessions-container")
    if not container: return
    container.innerHTML = ""
    
    py_weekday = datetime.now().weekday()
    # Python weekday(): 0=Mon, ..., 6=Sun. Mapping to UI: Mon=1, Sun=0.
    js_weekday = (py_weekday + 1) % 7
    
    today_str = date.today().isoformat()
    document.getElementById("today-full-date").innerText = datetime.now().strftime("%B %d, %Y")
    
    sessions = [s for s in state.schedule if int(s['day']) == js_weekday]
    
    if not sessions:
        container.innerHTML = "<div class='col-span-full py-20 text-center text-slate-400 font-medium'>No classes scheduled for today.</div>"
        return

    for sess in sorted(sessions, key=lambda x: x['start']):
        sub = get_subject(sess['subject_id'])
        if not sub: continue
        record = next((a for a in state.attendance if a['sched_id'] == sess['id'] and a['date'] == today_str), None)
        status = record['status'] if record else None
        
        card = document.createElement("div")
        card.className = "bg-white p-6 rounded-[2rem] border border-slate-200 shadow-sm relative overflow-hidden flex flex-col justify-between"
        card.innerHTML = f"""
            <div class="absolute top-0 left-0 w-1.5 h-full" style="background-color: {sub['color']}"></div>
            <div class="mb-8">
                <h4 class="text-xl font-bold text-slate-900 mb-1">{sub['name']}</h4>
                <div class="flex items-center gap-2 text-slate-400 font-medium text-sm">
                    <span class="px-2 py-0.5 rounded-full bg-slate-100 text-[10px] font-bold uppercase tracking-wider">{sess['type']}</span>
                    <span>{sess['start']} — {sess['end']}</span>
                </div>
            </div>
            <div class="flex gap-3">
                <button id="pres-{sess['id']}" class="flex-1 py-4 rounded-2xl font-bold text-sm border-2 transition-all {'bg-blue-600 border-blue-600 text-white shadow-lg' if status == 'Present' else 'bg-white text-slate-400 border-slate-100 hover:border-blue-200'}">Present</button>
                <button id="abs-{sess['id']}" class="flex-1 py-4 rounded-2xl font-bold text-sm border-2 transition-all {'bg-red-500 border-red-500 text-white shadow-lg' if status == 'Absent' else 'bg-white text-slate-400 border-slate-100 hover:border-red-200'}">Absent</button>
            </div>
        """
        container.appendChild(card)
        
        def mk_at(sid, stat):
            def inner(e): mark_attendance(sid, today_str, stat)
            return create_proxy(inner)
            
        p1, p2 = mk_at(sess['id'], "Present"), mk_at(sess['id'], "Absent")
        window._py_proxies.extend([p1, p2])
        document.getElementById(f"pres-{sess['id']}").addEventListener("click", p1)
        document.getElementById(f"abs-{sess['id']}").addEventListener("click", p2)

def mark_attendance(sched_id, date_str, status):
    state.attendance = [a for a in state.attendance if not (a['sched_id'] == sched_id and a['date'] == date_str)]
    state.attendance.append({
        "id": str(uuid.uuid4()), 
        "sched_id": sched_id, 
        "date": date_str, 
        "status": status
    })
    state.save()
    render_tracker()
    render_dashboard()

def render_subjects():
    list_el = document.getElementById("subjects-list")
    if not list_el: return
    list_el.innerHTML = ""
    
    if not state.subjects:
        list_el.innerHTML = "<div class='col-span-full py-10 text-center text-slate-300 italic'>No subjects added.</div>"
        return

    for sub in state.subjects:
        item = document.createElement("div")
        item.className = "flex items-center justify-between bg-white p-5 rounded-2xl border border-slate-100 shadow-sm"
        item.innerHTML = f"""
            <div class="flex items-center gap-4">
                <div class="w-10 h-10 rounded-xl flex items-center justify-center text-white font-bold" style="background-color: {sub['color']}">{sub['name'][0].upper()}</div>
                <div class="truncate">
                    <p class="font-bold text-slate-800 truncate">{sub['name']}</p>
                    <p class="text-[10px] text-slate-400 font-black uppercase tracking-widest">{sub['target']}% Goal</p>
                </div>
            </div>
            <button id="del-{sub['id']}" class="p-2 text-slate-200 hover:text-red-500 transition-all flex-shrink-0">
                <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap='round' stroke-linejoin='round' stroke-width='2' d='M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16'></path></svg>
            </button>
        """
        list_el.appendChild(item)
        
        def mk_del(sid):
            def inner(e):
                state.subjects = [s for s in state.subjects if s['id'] != sid]
                state.schedule = [s for s in state.schedule if s['subject_id'] != sid]
                state.save()
                render_all()
            return create_proxy(inner)
        
        p = mk_del(sub['id'])
        window._py_proxies.append(p)
        document.getElementById(f"del-{sub['id']}").addEventListener("click", p)

def render_calendar():
    container = document.getElementById("calendar-container")
    if not container: return
    container.innerHTML = ""
    grid = document.createElement("div")
    grid.className = "calendar-grid"
    grid.innerHTML += '<div class="h-12 border-b border-slate-100"></div>'
    for day in DAYS: 
        grid.innerHTML += f'<div class="h-12 border-b border-l border-slate-100 flex items-center justify-center text-[11px] font-black text-slate-400 uppercase tracking-widest">{day[:3]}</div>'
    
    for h in range(7, 22):
        grid.innerHTML += f'<div class="h-24 border-b border-slate-100 flex items-start justify-center pt-2 text-[10px] font-bold text-slate-300">{h:02d}:00</div>'
        for d_idx in range(7):
            cell = document.createElement("div")
            cell.className = "h-24 border-b border-l border-slate-50 p-1 flex flex-col gap-1 overflow-y-auto custom-scrollbar"
            cell_sessions = [s for s in state.schedule if int(s['day']) == d_idx and int(s['start'].split(':')[0]) == h]
            for sess in cell_sessions:
                sub = get_subject(sess['subject_id'])
                if not sub: continue
                cell.innerHTML += f"""
                    <div class="p-1 rounded bg-blue-50 border-l-2 text-[9px] font-bold shadow-sm" style="background-color: {sub['color']}15; border-color: {sub['color']}; color: {sub['color']}">
                        <div class="truncate">{sub['name']}</div>
                        <div class="opacity-70">{sess['start']}</div>
                    </div>
                """
            grid.appendChild(cell)
    container.appendChild(grid)

def navigate(target):
    state.active_tab = target
    for v in ["dash", "track", "sched", "subs"]:
        view_el = document.getElementById(f"view-{v}")
        nav_el = document.getElementById(f"nav-{v}")
        if not view_el or not nav_el: continue
        
        if v == target:
            view_el.classList.remove("hidden")
            nav_el.classList.add("active")
        else:
            view_el.classList.add("hidden")
            nav_el.classList.remove("active")
            
    if target == "dash": render_dashboard()
    elif target == "track": render_tracker()
    elif target == "sched": render_calendar()
    elif target == "subs": render_subjects()

def handle_add_subject(e):
    name_el = document.getElementById("in-sub-name")
    target_el = document.getElementById("in-sub-target")
    if not name_el: return
    
    name = name_el.value.strip()
    target_val = target_el.value.strip() if target_el else "75"
    if not name: return
    
    try:
        target = int(target_val) if target_val else 75
    except ValueError:
        target = 75

    state.subjects.append({
        "id": str(uuid.uuid4()), 
        "name": name, 
        "target": target, 
        "color": COLORS[len(state.subjects) % len(COLORS)]
    })
    state.save()
    name_el.value = ""
    if target_el: target_el.value = ""
    render_all()

def toggle_modal(e):
    modal = document.getElementById("modal-session")
    if not modal: return
    
    form_content = document.getElementById("modal-form-content")
    empty_content = document.getElementById("modal-empty-content")
    
    if modal.classList.contains("hidden"):
        if not state.subjects:
            form_content.classList.add("hidden")
            empty_content.classList.remove("hidden")
        else:
            empty_content.classList.add("hidden")
            form_content.classList.remove("hidden")
            sel = document.getElementById("sel-sub")
            if sel:
                sel.innerHTML = ""
                for s in state.subjects:
                    sel.innerHTML += f'<option value="{s["id"]}">{s["name"]}</option>'
        
        modal.classList.remove("hidden")
        modal.classList.add("flex")
    else:
        modal.classList.add("hidden")
        modal.classList.remove("flex")

def handle_save_sched(e):
    sub_el = document.getElementById("sel-sub")
    day_el = document.getElementById("sel-day")
    type_el = document.getElementById("sel-type")
    start_el = document.getElementById("in-start")
    end_el = document.getElementById("in-end")
    
    if not (sub_el and day_el and type_el and start_el and end_el): 
        print("Required elements not found")
        return
    
    sid = sub_el.value
    day = day_el.value
    type_ = type_el.value
    start = start_el.value
    end = end_el.value
    
    if not sid or not start or not end:
        print("Missing required values")
        # Visual feedback
        for el in [start_el, end_el]:
            if not el.value: el.classList.add("border-red-500")
            else: el.classList.remove("border-red-500")
        return
    
    # Successful save
    state.schedule.append({
        "id": str(uuid.uuid4()), 
        "subject_id": sid, 
        "day": day, 
        "type": type_, 
        "start": start, 
        "end": end
    })
    state.save()
    
    # Close and reset visuals
    for el in [start_el, end_el]: el.classList.remove("border-red-500")
    start_el.value = ""
    end_el.value = ""
    
    toggle_modal(None)
    render_all() # Re-render everything to update timetable and today's tracker

def render_all():
    render_dashboard()
    render_tracker()
    render_calendar()
    render_subjects()

def main():
    # Setup Nav
    for v in ["dash", "track", "sched", "subs"]:
        el = document.getElementById(f"nav-{v}")
        if el:
            def nav_fn(t=v): return create_proxy(lambda e: navigate(t))
            p = nav_fn()
            window._py_proxies.append(p)
            el.addEventListener("click", p)
    
    # Action Listeners
    p_save_sub = create_proxy(handle_add_subject)
    p_toggle = create_proxy(toggle_modal)
    p_save_sched = create_proxy(handle_save_sched)
    window._py_proxies.extend([p_save_sub, p_toggle, p_save_sched])

    btn_save_sub = document.getElementById("btn-save-sub")
    if btn_save_sub: btn_save_sub.addEventListener("click", p_save_sub)
    
    btn_add_sess = document.getElementById("btn-add-session")
    if btn_add_sess: btn_add_sess.addEventListener("click", p_toggle)
    
    btn_close_m = document.getElementById("btn-modal-close")
    if btn_close_m: btn_close_m.addEventListener("click", p_toggle)
    
    btn_save_m = document.getElementById("btn-modal-save")
    if btn_save_m: btn_save_m.addEventListener("click", p_save_sched)
    
    # Extra modal buttons
    btn_cancel_m = document.getElementById("btn-modal-cancel")
    if btn_cancel_m: btn_cancel_m.addEventListener("click", p_toggle)
    
    btn_redir_m = document.getElementById("btn-modal-redirect")
    if btn_redir_m:
        def redir_fn(e):
            toggle_modal(None)
            navigate("subs")
        p_redir = create_proxy(redir_fn)
        window._py_proxies.append(p_redir)
        btn_redir_m.addEventListener("click", p_redir)
    
    render_all()
    document.body.classList.add("py-ready")

if __name__ == "__main__":
    main()
