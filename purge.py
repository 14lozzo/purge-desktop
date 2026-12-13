import os
import tkinter as tk
from tkinter import ttk, filedialog
import threading
from collections import defaultdict
import stat
import hashlib
import shutil
import subprocess
import winreg
import ctypes
import sys
import subprocess
from tkinter import messagebox
from send2trash import send2trash
from pathlib import Path
current=None
history=[]
duplicates=[]
busy=False

root = tk.Tk()
root.title("PURGE Desktop by Rogue — V0.9")
root.geometry("1280x850")
root.minsize(960,650)
root.configure(bg="#17171b")
style=ttk.Style()
style.theme_use("clam")
style.configure("Treeview",rowheight=34,font=("Segoe UI",11))
style.configure("Treeview.Heading",font=("Segoe UI",11,"bold"))
style.configure(".",background="#18181d",foreground="#ededf2",font=("Segoe UI",11))
style.configure("TFrame",background="#18181d")
style.configure("TButton",font=("Segoe UI",11),padding=12,background="#303039",foreground="#ffffff",borderwidth=0)
style.map("TButton",background=[("active","#454550"),("disabled","#24242a")])
style.configure("Primary.TButton",background="#c92d49",foreground="white")
style.map("Primary.TButton",background=[("active","#e13b58"),("disabled","#63303b")])
style.configure("Danger.TButton",background="#38232b",foreground="#ff9aad")
style.configure("Treeview",background="#222229",fieldbackground="#222229",foreground="#ededf2",borderwidth=0,rowheight=38)
style.configure("Treeview.Heading",background="#303039",foreground="#ffffff",relief="flat")
style.map("Treeview",background=[("selected","#41465d")],foreground=[("selected","white")])
shell=tk.Frame(root,bg="#17171b")
shell.pack(fill="both",expand=True)
sidebar=tk.Frame(shell,bg="#202027",width=230)
sidebar.pack(side="left",fill="y")
sidebar.pack_propagate(False)
main=tk.Frame(shell,bg="#17171b")
main.pack(side="left",fill="both",expand=True)
tk.Label(sidebar,text="PURGE.",font=("Segoe UI",28,"bold"),bg="#202027",fg="#ff526d").pack(anchor="w",padx=22,pady=(26,0))
tk.Label(sidebar,text="DESKTOP  /  BY ROGUE",font=("Segoe UI",9),bg="#202027",fg="#a6a6b3").pack(anchor="w",padx=22,pady=(0,30))
def label(text,size=14):
    w=tk.Label(main,text=text,font=("Segoe UI",size),bg="#17171b",fg="white")
    w.pack(anchor="w",padx=28,pady=8)
    return w
label("O teu armazenamento",26)
label("Descobre o que ocupa espaço no teu computador.")
status=label("Escolhe uma pasta para começar.",11)
status.config(wraplength=850,justify="left")
def fmt(n):
    for unit in ("B","KB","MB","GB","TB"):
        if n<1024 or unit=="TB": return f"{n:.1f} {unit}"
        n/=1024
def category(path):
    ext=os.path.splitext(path)[1].lower()
    for name, extensions in {"Fotografias":".jpg .jpeg .png .gif .webp .heic .raw","Vídeos":".mp4 .mov .mkv .avi .webm","Documentos":".pdf .docx .xlsx .pptx .txt","Música":".mp3 .wav .flac","Compactados":".zip .rar .7z","Aplicações":".exe .msi"}.items():
        if ext in extensions.split(): return name
    return "Outros"
def choose(path=None, remember=True):
    global current,busy
    if busy:return
    path=path or filedialog.askdirectory()
    if not path:return
    path=os.path.normpath(os.path.abspath(path))
    if remember and current and current!=path:history.append(current)
    current=path
    busy=True
    button.config(state="disabled")
    status.config(text="A analisar: "+path)
    advice.config(text="A procurar ficheiros grandes e duplicados…")
    def scan():
        import heapq
        totals=defaultdict(int)
        folders=defaultdict(int)
        sizes=defaultdict(list)
        largest=[]
        count=0
        errors=0
        def error(e):
            nonlocal errors
            errors+=1
        for base,dirs,files in os.walk(path,followlinks=False,onerror=error):
            def safe(d):
                try:
                    s=os.lstat(os.path.join(base,d))
                    return not (getattr(s,"st_file_attributes",0)&1024) and not stat.S_ISLNK(s.st_mode)
                except OSError:return False
            dirs[:]=[d for d in dirs if safe(d)]
            for f in files:
                p=os.path.join(base,f)
                try:
                    s=os.lstat(p)
                    if not stat.S_ISREG(s.st_mode) or getattr(s,"st_file_attributes",0)&1024:continue
                    n=s.st_size
                except OSError:
                    errors+=1
                    continue
                totals[category(p)]+=n
                folders[os.path.relpath(p,path).split(os.sep)[0]]+=n
                count+=1
                if n>0 and allowed(p) and s.st_nlink==1:sizes[n].append(p)
                heapq.heappush(largest,(n,p))
                if len(largest)>200:heapq.heappop(largest)
        groups=[]
        for n,paths in sizes.items():
            if len(paths)<2:continue
            hashes=defaultdict(list)
            for p in paths:
                try:hashes[digest(p)].append(p)
                except OSError:continue
            for h,ps in hashes.items():
                if len(ps)>1:groups.append((n,h,sorted(ps)))
        def done():
            global busy,duplicates
            busy=False
            duplicates=groups
            biggest=sorted(folders.items(),key=lambda x:-x[1])[:3]
            advice.config(text="Revê primeiro: "+", ".join(k+" ("+fmt(v)+")" for k,v in biggest)+" | Cópias sugeridas: "+fmt(sum(n*(len(ps)-1) for n,h,ps in groups)))

            tree.delete(*tree.get_children())
            for n,p in sorted(largest,reverse=True):tree.insert("","end",values=(os.path.basename(p),fmt(n),p))
            summary.config(text="   |   ".join(f"{k}: {fmt(v)}" for k,v in sorted(totals.items(),key=lambda x:-x[1])))
            status.config(text=f"{path} | {count:,} ficheiros · {fmt(sum(totals.values()))} · {errors} erros de acesso")
            button.config(state="normal")
            draw_map(folders,path)
        root.after(0,done)
    threading.Thread(target=scan,daemon=True).start()
def allowed(p):
    # Restrict destructive actions to ordinary personal folders.
    try:
        p=Path(os.path.abspath(p))
        home=Path.home()
        protected=[home,home/"AppData",home/"Desktop",home/"Documents",home/"Downloads",home/"Pictures",home/"Videos",home/"Music"]
        for key in ("SystemRoot","ProgramFiles","ProgramFiles(x86)","ProgramData","USERPROFILE","PUBLIC"):
            v=os.environ.get(key)
            if v and key not in ("USERPROFILE","PUBLIC"):protected.append(Path(v))
        if p==Path(p.anchor) or p in protected:return False
        if any(p in q.parents for q in protected):return False
        if any(q in p.parents for q in protected if q not in [home,home/"Desktop",home/"Documents",home/"Downloads",home/"Pictures",home/"Videos",home/"Music"]):return False
        forbidden={"windows","program files","program files (x86)","programdata","appdata","system volume information","$recycle.bin","recovery","boot","efi","windowsapps"}
        if any(x.lower() in forbidden for x in p.parts[1:]):return False
        # Permit personal subfolders under the current user, not other profiles.
        if "users" in [x.lower() for x in p.parts] and home not in p.parents:return False
        for q in (p,*p.parents):
            st=q.lstat()
            attrs=getattr(st,"st_file_attributes",0)
            if stat.S_ISLNK(st.st_mode) or attrs&1024:return False
            # A drive root may carry the SYSTEM attribute; it is not the deletion target.
            if q!=Path(q.anchor) and attrs&4:return False
        return True
    except OSError:return False
def digest(p):
    h=hashlib.sha256()
    with open(p,"rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):h.update(chunk)
    return h.hexdigest()
def back():
    if not busy and history:choose(history.pop(),False)
    elif not busy and current:home()
def home():
    global current,duplicates
    if busy:return
    current=None
    history.clear()
    duplicates=[]
    tree.delete(*tree.get_children())
    draw_map({},"")
    summary.config(text="")
    advice.config(text="")
    status.config(text="Escolhe uma pasta para começar.")
def installed_app(path):
    target=os.path.normcase(os.path.abspath(path))
    keypath=r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
    for hive in (winreg.HKEY_LOCAL_MACHINE,winreg.HKEY_CURRENT_USER):
        for view in (winreg.KEY_WOW64_64KEY,winreg.KEY_WOW64_32KEY):
            try:
                with winreg.OpenKey(hive,keypath,0,winreg.KEY_READ|view) as key:
                    for i in range(winreg.QueryInfoKey(key)[0]):
                        try:
                            with winreg.OpenKey(key,winreg.EnumKey(key,i)) as app:
                                loc=winreg.QueryValueEx(app,"InstallLocation")[0]
                                if not loc or os.path.normcase(os.path.abspath(os.path.expandvars(loc.strip('"'))))!=target:continue
                                name=winreg.QueryValueEx(app,"DisplayName")[0]
                                command=winreg.QueryValueEx(app,"UninstallString")[0]
                                if command:return name,command
                        except OSError:continue
            except OSError:continue
    return None
def launch_uninstaller(app):
    name,command=app
    if not messagebox.askyesno("Desinstalar aplicação",f"Abrir o desinstalador oficial de {name}?"):return
    try:
        # Use the registered interactive command, never a quiet uninstall string.
        command=os.path.expandvars(command)
        if command.lower().startswith("msiexec"):
            import re
            command=re.sub(r"(?i)/i(?=\\s|\\{)", "/x",command,count=1)
        subprocess.Popen(command,shell=False)
        messagebox.showinfo("Desinstalação","Conclui a desinstalação na janela do programa. Depois analisa novamente a localização.")
    except OSError as e:
        messagebox.showerror("Não foi possível abrir",str(e))
def uninstall_current():
    if busy or not current:return
    app=installed_app(current)
    if app:launch_uninstaller(app)
    elif messagebox.askyesno("Aplicações instaladas","Não encontrei um desinstalador registado para esta pasta. Abrir a lista de aplicações do Windows?"):
        os.startfile("ms-settings:appsfeatures")
def restart_admin():
    if ctypes.windll.shell32.IsUserAnAdmin():
        messagebox.showwarning("Acesso recusado","O PURGE já tem permissões de administrador. Fecha o programa que utiliza a pasta ou verifica as permissões no Explorador.")
        return
    if not messagebox.askyesno("Permissões de administrador","Reabrir o PURGE como administrador? O Windows irá pedir autorização. Nenhum ficheiro será apagado automaticamente."):return
    args=sys.argv[1:] if getattr(sys,"frozen",False) else [os.path.abspath(__file__),*sys.argv[1:]]
    if current:args=["--folder",current] if getattr(sys,"frozen",False) else [os.path.abspath(__file__),"--folder",current]
    result=ctypes.windll.shell32.ShellExecuteW(None,"runas",sys.executable,subprocess.list2cmdline(args),None,1)
    if result>32:root.destroy()
    else:messagebox.showwarning("Autorização não concedida","Não foi possível iniciar como administrador.")
def remove_folder():
    if busy or not current:return
    p=os.path.normpath(os.path.abspath(current))
    app=installed_app(p)
    if app:
        launch_uninstaller(app)
        return
    if not allowed(p):
        messagebox.showwarning("Pasta protegida","Esta localização está protegida ou não pode ser verificada. Caminho: "+p+"\nVerifica se contém ligações ou atributos de sistema.")
        return
    if messagebox.askyesno("Confirmar","Eliminar DEFINITIVAMENTE esta pasta e todo o seu conteúdo? Esta ação não pode ser desfeita.\\n"+p):
        try:
            if not allowed(p):raise OSError("Pasta protegida")
            for base,dirs,files in os.walk(p,followlinks=False,onerror=lambda e: (_ for _ in ()).throw(e)):
                for name in dirs+files:
                    st=os.lstat(os.path.join(base,name))
                    if stat.S_ISLNK(st.st_mode) or getattr(st,"st_file_attributes",0)&(1024|4):
                        raise OSError("A pasta contém elementos protegidos ou ligações.")
            shutil.rmtree(os.path.normpath(os.path.abspath(p)))
            history.clear()
            choose(os.path.dirname(p),False)
        except Exception as e:
            if isinstance(e,PermissionError) or getattr(e,"winerror",None) in (5,1314) or getattr(e,"errno",None)==13:
                restart_admin()
            else:messagebox.showerror("Não foi possível remover",str(e))
def show_duplicates():
    if busy:return
    win=tk.Toplevel(root)
    win.title("Duplicados — rever antes de eliminar")
    win.geometry("1000x600")
    win.configure(bg="#18181d")
    win.transient(root)
    win.grab_set()
    tk.Label(win,bg="#18181d",fg="white",font=("Segoe UI",12),text="Selecionámos cópias. O ficheiro a manter aparece na coluna Manter.",wraplength=850).pack(pady=12)
    t=ttk.Treeview(win,columns=("copy","keep","size"),show="headings",selectmode="extended")
    for k,title,w in [("copy","Cópia sugerida",350),("keep","Manter",350),("size","Tamanho",100)]:
        t.heading(k,text=title);t.column(k,width=w)
    t.pack(fill="both",expand=True)
    records={}
    for n,h,ps in duplicates:
        for p in ps[1:]:
            i=t.insert("","end",values=(p,ps[0],fmt(n)))
            records[i]=(p,ps[0],h)
    t.selection_set(list(records))
    def remove():
        selected=t.selection()
        if not selected:return
        if not messagebox.askyesno("Confirmar",f"Eliminar DEFINITIVAMENTE {len(selected)} cópias selecionadas? Esta ação não pode ser desfeita.",parent=win):return
        failed=0
        for i in selected:
            p,keep,h=records[i]
            try:
                if not allowed(p) or not allowed(keep) or os.path.samefile(p,keep) or digest(p)!=h or digest(keep)!=h:raise OSError("Ficheiro alterado")
                os.remove(os.path.normpath(os.path.abspath(p)))
            except Exception:failed+=1
        messagebox.showinfo("Resultado",f"Eliminados: {len(selected)-failed}. Não removidos: {failed}.",parent=win)
        win.destroy()
        choose(current,False)
    ttk.Button(win,text="Eliminar definitivamente os selecionados",command=remove).pack(pady=8)
    ttk.Button(win,text="Desselecionar tudo",command=lambda:t.selection_remove(t.selection())).pack()
nav=ttk.Frame(main)
nav.pack(fill="x",padx=28,pady=8)
button=ttk.Button(nav,text="Analisar pasta",command=choose,style="Primary.TButton")
button.pack(side="right")
ttk.Button(nav,text="←  Voltar",command=back).pack(side="left")
for title,cmd in [("Início",home),("Duplicados",show_duplicates)]:
    ttk.Button(sidebar,text=title,command=cmd).pack(fill="x",padx=16,pady=5)
tk.Label(sidebar,text="GESTÃO DA PASTA",bg="#202027",fg="#a6a6b3",font=("Segoe UI",9)).pack(side="bottom",pady=8)
ttk.Button(sidebar,text="Apagar esta pasta",command=remove_folder,style="Danger.TButton").pack(side="bottom",fill="x",padx=16,pady=20)
ttk.Button(sidebar,text="Desinstalar aplicação",command=uninstall_current).pack(side="bottom",fill="x",padx=16,pady=5)
advice=label("",12)
advice.config(wraplength=950,justify="left")
summary=label("",11)
summary.config(wraplength=900,justify="left")
label("Mapa de armazenamento — clica numa pasta para explorar",16)
canvas=tk.Canvas(main,height=180,bg="#24242b",highlightthickness=0)
canvas.pack(fill="x",padx=28)
map_data=({}, "")
def draw_map(folders,path):
    global map_data
    map_data=(folders,path)
    canvas.delete("all")
    total=sum(folders.values())
    if not total:return
    items=sorted(folders.items(),key=lambda x:-x[1])
    top=items[:12]
    if len(items)>12:top.append(("Outros elementos",sum(n for _,n in items[12:])))
    width=max(canvas.winfo_width(),1)
    colors=["#9e2940","#315b82","#386b60","#785c35","#64518a"]
    def tile(group,x,y,w,h,depth=0):
        if not group:return
        if len(group)==1:
            name,n=group[0]
            tag="tile"+str(len(canvas.find_all()))
            canvas.create_rectangle(x,y,x+w,y+h,fill=colors[depth%len(colors)],outline="#17171b",width=2,tags=tag)
            if w>75 and h>35:
                canvas.create_text(x+8,y+8,anchor="nw",text=name[:max(5,int(w/9))]+"\n"+fmt(n),fill="white",font=("Segoe UI",10),tags=tag)
            target=os.path.join(path,name)
            if name!="Outros elementos" and os.path.isdir(target) and not os.path.islink(target):
                canvas.tag_bind(tag,"<Button-1>",lambda e,p=target: choose(p) if str(button["state"])=="normal" else None)
            return
        a=sum(n for _,n in group)
        if not a:return
        k=1
        while k<len(group)-1 and sum(n for _,n in group[:k])<a/2:k+=1
        f=sum(n for _,n in group[:k])/a
        if w>=h:
            tile(group[:k],x,y,w*f,h,depth+1)
            tile(group[k:],x+w*f,y,w*(1-f),h,depth+2)
        else:
            tile(group[:k],x,y,w,h*f,depth+1)
            tile(group[k:],x,y+h*f,w,h*(1-f),depth+2)
    tile([(k,n) for k,n in top if n>0],0,0,width,180)
canvas.bind("<Configure>",lambda e:draw_map(*map_data))
label("Os 200 ficheiros maiores",16)
frame=ttk.Frame(main)
frame.pack(fill="both",expand=True,padx=28,pady=(0,28))
tree=ttk.Treeview(frame,columns=("name","size","path"),show="headings")
for key,title,width in [("name","Ficheiro",260),("size","Tamanho",110),("path","Localização",500)]:
    tree.heading(key,text=title)
    tree.column(key,width=width)
scroll=ttk.Scrollbar(frame,orient="vertical",command=tree.yview)
tree.configure(yscrollcommand=scroll.set)
scroll.pack(side="right",fill="y")
tree.pack(fill="both",expand=True)
ttk.Button(sidebar,text="Reabrir como administrador",command=restart_admin).pack(fill="x",padx=16,pady=12)
if "--folder" in sys.argv:
    i=sys.argv.index("--folder")
    if i+1<len(sys.argv) and os.path.isdir(sys.argv[i+1]):
        root.after(250,lambda:choose(sys.argv[i+1]))
root.mainloop()
