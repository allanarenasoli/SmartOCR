import ctypes
import json
import secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import subprocess
import unicodedata
from difflib import SequenceMatcher
import os
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass
import customtkinter as ctk
import cv2
import mss
import numpy as np
import pytesseract
from PIL import Image, ImageTk

path = r'C:\Program Files\Tesseract-OCR\tesseract.exe'
# The installer keeps model files private to SmartOCR, even with a shared engine.
app_dir = os.path.dirname(os.path.abspath(__file__))
engine_file = os.path.join(app_dir, 'tesseract-path.txt')
if os.path.isfile(engine_file):
    with open(engine_file, encoding='utf-8-sig') as cfg:
        engine_path = cfg.read().strip()
    if os.path.isabs(engine_path) and os.path.basename(engine_path).lower() == 'tesseract.exe' and os.path.isfile(engine_path):
        path = engine_path
model_dir = os.path.join(app_dir, 'tessdata')
if all(os.path.isfile(os.path.join(model_dir, lang + '.traineddata')) for lang in ('por', 'eng')):
    os.environ['TESSDATA_PREFIX'] = model_dir
if os.path.isfile(path):
    pytesseract.pytesseract.tesseract_cmd = path
ctk.set_appearance_mode('dark')
ctk.set_default_color_theme('blue')

HTML = '<!doctype html><html lang="pt-BR"><meta charset="utf-8"><title>SmartOCR Benchmark privado</title><style>body{background:#303236;color:#eee;font:20px system-ui;max-width:1100px;margin:70px auto;padding:20px}#source{font:30px monospace;line-height:1.6;background:#202225;padding:24px;white-space:pre-wrap}textarea{width:100%;height:100px;font:24px monospace}button{padding:12px}#stats{color:#f0cb55}</style><h1>SmartOCR • Benchmark privado V1.9</h1><p>60 segundos • Português • Sem envio de resultados</p><button id="reset">Reiniciar</button><p id="connection">Conectando...</p><p id="stats">Aguardando início</p><div id="source"></div><p>Transcreva o trecho acima:</p><textarea id="entry" spellcheck="false" autocomplete="off"></textarea><script>const TOKEN="__TOKEN__";const phrases=[\'Hoje, João tomou café. Amanhã, São Paulo terá chuva.\',\'A música começou às três. Você ouviu o coração?\',\'Computação, ciência e ação: tudo exige atenção.\',\'Falar assim: é preciso aprender. Um novo caminho começa.\',\'O órgão público publicou informações. José chegou cedo.\'];let i=0,start=0,total=0,correct=0,done=false,automated=false;const src=document.querySelector(\'#source\'),entry=document.querySelector(\'#entry\'),stats=document.querySelector(\'#stats\');function show(){src.textContent=phrases[i%phrases.length]}function reset(){i=total=correct=start=0;done=false;automated=false;entry.disabled=false;entry.value=\'\';show();stats.textContent=\'Aguardando início\';entry.focus()}function update(){if(!start)return;let elapsed=Math.min(60,(performance.now()-start)/1000);let v=entry.value,ref=src.textContent,c=0;for(let j=0;j<v.length;j++)if(v[j]===ref[j])c++;stats.textContent=`${Math.ceil(60-elapsed)} s | PPM: ${((correct+c)/5*60/Math.max(elapsed,1)).toFixed(1)} | Precisão: ${((correct+c)/Math.max(1,total+v.length)*100).toFixed(1)}%`;if(elapsed>=60){done=true;entry.disabled=true}}function advance(){let v=entry.value,ref=src.textContent;total+=Math.max(v.length,ref.length);for(let j=0;j<v.length;j++)if(v[j]===ref[j])correct++;i++;entry.value=\'\';show()}entry.addEventListener(\'input\',()=>{if(done)return;if(!start)start=performance.now();let ref=src.textContent,v=entry.value;if(!automated&&v.length>=ref.length)advance();update()});document.querySelector(\'#reset\').onclick=reset;setInterval(update,100);reset();\nlet polling=false;setInterval(async()=>{if(polling)return;polling=true;try{const r=await fetch(\'queue?token=\'+TOKEN,{cache:\'no-store\'});if(!r.ok)throw Error(r.status);const d=await r.json();document.querySelector(\'#connection\').textContent=\'SmartOCR conectado\';for(const ch of d.text){if(done)break;automated=true;if(ch.charCodeAt(0)===10){advance();update();continue;}entry.value+=ch;entry.dispatchEvent(new Event(\'input\'));}}catch(e){document.querySelector(\'#connection\').textContent=\'Falha na conexão: \'+e.message;}finally{polling=false}},40);\n</script></html>'

from ctypes import wintypes as wt

user = ctypes.WinDLL('user32', use_last_error=True)
kernel = ctypes.WinDLL('kernel32', use_last_error=True)
user.GetForegroundWindow.restype = wt.HWND
user.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
kernel.OpenProcess.restype = wt.HANDLE
kernel.QueryFullProcessImageNameW.argtypes = [wt.HANDLE, wt.DWORD, wt.LPWSTR, ctypes.POINTER(wt.DWORD)]
kernel.CloseHandle.argtypes = [wt.HANDLE]

class Keyboard(ctypes.Structure):
    _fields_ = [('vk', wt.WORD), ('scan', wt.WORD), ('flags', wt.DWORD),
                ('time', wt.DWORD), ('extra', ctypes.c_size_t)]

class Payload(ctypes.Union):
    _fields_ = [('keyboard', Keyboard), ('mouse', ctypes.c_byte * (32 if ctypes.sizeof(ctypes.c_void_p)==8 else 24))]

class Input(ctypes.Structure):
    _fields_ = [('kind', wt.DWORD), ('payload', Payload)]

def brave_window():
    hwnd = user.GetForegroundWindow()
    pid = wt.DWORD()
    if not hwnd or not user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid)):
        return None
    handle = kernel.OpenProcess(0x1000, False, pid.value)
    if handle:
        try:
            name = ctypes.create_unicode_buffer(32768)
            size = wt.DWORD(len(name))
            if kernel.QueryFullProcessImageNameW(handle, 0, name, ctypes.byref(size)):
                if os.path.basename(name.value).lower() == 'brave.exe':
                    return hwnd
        finally:
            kernel.CloseHandle(handle)
    return None

def type_char(ch):
    raw = ch.encode('utf-16-le')
    events = (Input * len(raw))()
    for i in range(0, len(raw), 2):
        unit = int.from_bytes(raw[i:i+2], 'little')
        for j in (0, 1):
            events[i+j].kind = 1
            events[i+j].payload.keyboard = Keyboard(0, unit, 4 | (2*j), 0, 0)
    if user.SendInput(len(events), events, ctypes.sizeof(Input)) != len(events):
        raise OSError('Windows bloqueou a digitação')

def clean_text(text):
    return ' '.join(unicodedata.normalize('NFC', text).split())

def uniform_ink(image):
    # Em fundos saturados, a compressão colore as bordas das letras.
    # Use luminosidade apenas se o contraste for suficiente.
    rgb = np.asarray(image)
    bg = np.median(rgb[::4,::4],axis=(0,1))
    if np.ptp(bg)<70:
        return None
    gray = cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY)
    base = float(bg @ np.array([.299,.587,.114]))
    delta = base-gray.astype(np.float32)
    if base<128:
        delta = -delta
    if (delta>54).mean()<.009 or (delta < -38).mean()>.012:
        return None
    # Não perca letras de tom diferente mas de luminosidade próxima ao fundo.
    distant = np.max(np.abs(rgb.astype(np.int16)-bg.astype(np.int16)),axis=2)>65
    if np.count_nonzero(distant & (np.abs(delta)<18))>.14*np.count_nonzero(distant):
        return None
    return np.clip(255-2*delta,0,255).astype(np.uint8)

def color_ink(image):
    natural = uniform_ink(image)
    if natural is not None:
        return natural
    # Diferença máxima de canal: preserva inclusive cores de luminância igual.
    rgb = np.asarray(image)
    distance = np.zeros(rgb.shape[:2],np.uint8)
    for channel in cv2.split(rgb):
        bg = int(np.bincount(channel.ravel(),minlength=256).argmax())
        cv2.max(distance,cv2.absdiff(channel,bg),dst=distance)
    # Um retângulo de destaque é o fundo local do caractere ativo.
    # Remova o preenchimento antes de procurar cursor, linhas e caracteres.
    if distance.shape[0]>=12:
        mask = (distance>28).astype(np.uint8)
        occupied = np.flatnonzero(mask.any(axis=0))
        if len(occupied):
            start = int(occupied[0])
            end = min(mask.shape[1],start+70)
            for x,y,w,h,n in cv2.connectedComponentsWithStats(mask[:,start:end])[2][1:]:
                if x>5 or h<12 or w<6 or w>h*1.2 or n<.86*w*h:
                    continue
                rect = np.s_[y:y+h,start+x:start+x+w]
                block = rgb[rect]
                local = np.median(block,axis=(0,1)).astype(np.int16)
                delta = np.max(np.abs(block.astype(np.int16)-local),axis=2)
                if (delta<12).mean()<.45 or delta.max()<30:
                    continue
                # A borda vertical de inserção não pertence à letra.
                for col in range(min(4,w)):
                    if (delta[:,col]>22).mean()>.85:
                        delta[:,col]=0
                distance[rect] = delta.astype(np.uint8)
    # Normalize localmente para que uma letra forte não apague as vizinhas.
    peak = cv2.dilate(distance, np.ones((9,7),np.uint8))
    return 255-cv2.divide(distance, np.maximum(peak,24),scale=255)

def underline_end(crop):
    ink = (color_ink(crop)<160).astype(np.uint8)
    base = ink[int(len(ink)*.72):]
    runs = cv2.morphologyEx(base,cv2.MORPH_OPEN,np.ones((1,25),np.uint8))
    xs = np.flatnonzero(runs.any(axis=0))
    if len(xs) and np.count_nonzero(runs.any(axis=1))<=4:
        return int(xs[-1])+1
    return 0

def underlined(image):
    return bool(underline_end(image))

def caret_column(crop):
    ink = color_ink(crop)<160
    height = len(ink)
    # A barra de inserção ultrapassa tanto o topo como a base das letras.
    if height < 18:
        return None
    counts = ink.sum(axis=0)
    candidates = np.flatnonzero(counts >= height-7)
    for x in candidates:
        y = np.flatnonzero(ink[:,x])
        if len(y)<14 or y[-1]-y[0]+1 != len(y):
            continue
        others = ink.sum(axis=1)-ink[:,max(0,x-4):x+5].sum(axis=1)
        body = np.flatnonzero(others>=2)
        if not len(body) or body[0]-y[0]<3 or (y[-1]-body[-1]<3 and body[0]-y[0]<6):
            continue
        end = int(x)+1
        while end<len(counts) and counts[end]>=height-7:
            end+=1
        if end-x<=5:
            return end
    return None

def remaining(parts, i, x):
    crop = parts[i][0]
    if x>=crop.width-2:
        return parts[i+1:]
    rgb = np.array(crop)
    rgb[:,:x] = np.median(rgb,axis=(0,1))
    active = bands(Image.fromarray(rgb),1)
    return active + parts[i+1:]

def single_dark_line(image):
    # O brilho do cursor pode unir o primeiro caractere à barra na máscara.
    # Procure a haste antes de normalizar o contraste e mantenha a coluna vizinha.
    gray = cv2.cvtColor(np.asarray(image),cv2.COLOR_RGB2GRAY)
    base = int(np.median(gray))
    if base>70 or gray.shape[0]<16:
        return None
    bright = (gray>base+130).astype(np.uint8)
    tall = cv2.morphologyEx(bright,cv2.MORPH_OPEN,np.ones((14,1),np.uint8))
    # A haste do i pode tocar o cursor. Separe por altura de cada coluna
    # antes de agrupar, preservando a letra e seu ponto.
    lengths = tall.sum(axis=0)
    if not lengths.any():
        return None
    tall[:,lengths<.82*lengths.max()] = 0
    for x,y,w,h,n in cv2.connectedComponentsWithStats(tall)[2][1:]:
        if x>gray.shape[1]*.24 or w>max(5,h*.14) or n<.8*w*h:
            continue
        # Confirme que a barra antecede as letras e ultrapassa a altura delas.
        region = gray[y:y+h]
        if (region[:,:max(0,x-8)]>base+46).sum()>6:
            continue
        body = region[:,x+w+5:]>base+31
        rows = np.flatnonzero(body.sum(axis=1)>=3)
        if len(rows)<7 or rows[-1]-rows[0]>h*.86 or rows[0]+h-rows[-1]<6:
            continue
        plane = region.copy()
        plane[:,:x+w] = base
        # Remova o halo sem descartar a cedilha e os acentos.
        plane = cv2.copyMakeBorder(plane,6,6,4,4,cv2.BORDER_CONSTANT,value=base)
        return Image.fromarray(plane).convert('RGB')
    return None

def locate_insert(crop):
    """Localize uma barra vertical ou um destaque retangular de um caractere."""
    rgb = np.asarray(crop)
    h,w = rgb.shape[:2]
    if h<14 or w<10:
        return None
    bg = np.median(rgb[::3,::3],axis=(0,1)).astype(np.int16)
    diff = np.max(np.abs(rgb.astype(np.int16)-bg),axis=2)
    # Detecte a haste por coluna, mesmo quando encosta numa letra.
    # Um realce forte pode estar colado ao fundo colorido da parte digitada.
    saturated = (diff>78).sum(axis=0)>=max(14,int(.60*h))
    saturated=cv2.morphologyEx(saturated[None,:].astype(np.uint8),cv2.MORPH_CLOSE,np.ones((1,7),np.uint8))[0]
    for left,right in np.flatnonzero(np.diff(np.r_[0,saturated,0])).reshape(-1,2):
        if not 6<=right-left<=h*.85:
            continue
        block=rgb[:,left:right]
        tone=np.median(block,axis=(0,1))
        flat=np.max(np.abs(block.astype(float)-tone),axis=2)<30
        if flat.mean()>.40 and np.max(np.abs(tone-bg))>75:
            return int(left),int(right),'cell'
    ink = (diff>=24).astype(np.uint8)
    tall = cv2.morphologyEx(ink,cv2.MORPH_OPEN,np.ones((max(10,int(h*.62)),1),np.uint8))
    lengths = tall.sum(axis=0)
    peak = int(lengths.max())
    if peak<max(13,h*.65):
        return None
    cols = (lengths>=peak*.92).astype(np.int8)
    spans = np.flatnonzero(np.diff(np.r_[0,cols,0])).reshape(-1,2)
    choices=[]
    for a,b in spans:
        a,b=int(a),int(b)
        if b-a>peak*.95:
            continue
        body=ink.sum(axis=1)-ink[:,max(0,a-5):b+5].sum(axis=1)
        ys=np.flatnonzero(body>=2)
        bar=np.flatnonzero(tall[:,a])
        if len(ys)<5 or len(bar)<12:
            continue
        top,base=int(bar[0]),int(bar[-1])
        # Ignore ruído isolado, sublinhados e o halo ao redor do cursor.
        core=np.flatnonzero(body>=max(2,int(body.max()*.07)))
        if not len(core) or top+3>core[0] or (base-core[-1]<2 and core[0]-top<6) or base-top-(core[-1]-core[0])<5:
            continue
        if b-a<=max(5,peak*.14):
            choices.append((a,b,'bar'))
        elif b-a>=7:
            block=rgb[top:base+1,a:b].astype(np.int16)
            tone=np.median(block,axis=(0,1))
            d=np.max(np.abs(block-tone),axis=2)
            if (d<22).mean()>.45 and np.max(np.abs(tone-bg))>30:
                choices.append((a,b,'cell'))
    return choices[0] if len(choices)==1 else None

def cursor_parts(parts):
    for i,(crop,patch) in enumerate(parts):
        pos=locate_insert(crop)
        if pos is None:
            continue
        a,b,kind=pos
        rgb=np.array(crop)
        bg=np.median(rgb[::3,::3],axis=(0,1))
        start=a if kind=='cell' else b
        before=np.max(np.abs(rgb[:,:max(0,a-6)].astype(float)-bg),axis=2)
        mid=np.count_nonzero(before>35)>12
        space=False
        if kind=='cell':
            rgb[:,:a]=bg
            block=rgb[:,a:b]
            tone=np.median(block,axis=(0,1))
            # Suprima o realce, sem confundi-lo com os pixels da letra.
            if bg.mean()>130 and tone.mean()>130:
                mask=block.min(axis=2)>92
                block[mask]=bg
                for col in range(min(3,b-a)):
                    if (np.max(np.abs(block[:,col].astype(float)-bg),axis=1)>45).mean()>.55:
                        block[:,col]=bg
                space=mid and np.count_nonzero(block.mean(axis=2)<120)<3
            active=Image.fromarray(rgb)
        else:
            rgb[:,:start]=bg
            if kind=='bar':
                # Descarte apenas o brilho da barra no lado ainda não escrito.
                tail=rgb[:,start:start+6]
                tail[np.max(np.abs(tail.astype(float)-bg),axis=2)<40]=bg
            active=Image.fromarray(rgb)
        rest=bands(active,1)
        if not rest:
            return (i,a,'end'),parts[i+1:]
        segment,mask=rest[0]
        if kind=='bar' and bg.mean()<70:
            segment.info['single_dark']=True
        if mid and kind=='bar':
            # Há um espaço ainda não digitado quando a barra encosta na
            # palavra anterior e a próxima começa uma célula adiante.
            cols=np.flatnonzero((np.max(np.abs(np.asarray(crop).astype(float)-bg),axis=2)>44).sum(axis=0)>=2)
            prev=cols[cols<a-1]
            nxt=cols[cols>b]
            if len(prev) and len(nxt):
                space = a-prev[-1]<crop.height*.18 and nxt[0]-b>=crop.height*.29
        # Registre a proximidade da barra para checar aspas parcialmente cobertas.
        if not mid and kind=='bar':
            visible = np.max(np.abs(rgb[:,b:].astype(float)-bg),axis=2)
            cols = np.flatnonzero((visible>18).sum(axis=0)>=2)
            if len(cols) and cols[0]<=max(3,crop.height*.09):
                segment.info['initial_bar']=True
        segment.info['resumed']=mid
        segment.info['leading_space']=space
        return (i,a,kind),[(segment,mask)]+parts[i+1:]
    return None,parts


def list_parts(image,limit,ahead=None,previous=None):
    parts = bands(image,limit)
    if limit==1 and parts:
        clean = single_dark_line(parts[0][0])
        if clean is not None:
            clean.info['single_dark'] = True
            return [(clean,parts[0][1])]
    return select_active(parts,ahead,previous)

def select_active(parts, ahead=None, previous=None):
    # A rolagem pode deixar a linha concluída no topo enquanto o cursor
    # ainda atravessa a tela. Confirme primeiro a sequência já prevista.
    if ahead:
        for i,(_,patch) in enumerate(parts):
            if matches_upcoming(ahead[0],patch):
                return parts[i:]
    if previous is not None:
        for i,(_,patch) in enumerate(parts[:-1]):
            if same_line(previous,patch):
                return parts[i+1:]
    for i,(crop,_) in enumerate(parts):
        x = caret_column(crop)
        if x is None:
            continue
        return remaining(parts,i,x)
    # O cursor pode piscar. Localize o último trecho já marcado pelo site.
    for i in reversed(range(len(parts))):
        x = underline_end(parts[i][0])
        if x:
            return remaining(parts,i,x)
    return parts

def prepare_image(image, enhance):
    gray = color_ink(image)
    marked = False
    if enhance:
        # Um fundo preenchido ocupa uma região retangular; letras isoladas não.
        solid = cv2.morphologyEx((gray<155).astype(np.uint8),cv2.MORPH_OPEN,np.ones((10,14),np.uint8))
        marked = bool(solid.any())
        gray = cv2.resize(gray, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    return cv2.copyMakeBorder(gray, 12,12,12,12, cv2.BORDER_CONSTANT, value=255), marked

def scan_rows(arr, lang, psm=6):
    data = pytesseract.image_to_data(arr, lang=lang, config=f'--psm {psm}',
                                    output_type=pytesseract.Output.DICT, timeout=15)
    rows = {}
    for i, raw in enumerate(data['text']):
        word = unicodedata.normalize('NFC', raw.strip())
        if word:
            key = tuple(data[k][i] for k in ('page_num','block_num','par_num','line_num'))
            rows.setdefault(key, []).append((word, float(data['conf'][i])))
    return list(rows.values())

def valid_word(word):
    import re
    if word in ('—','–','-','‐','‑'):
        return True
    word = word.strip(chr(39) + '“”«»"‘’.,;:!?…()[]—–')
    return (bool(re.fullmatch(r"[^\W\d_]+(?:[-'’—–][^\W\d_]+)*", word))
            and all(part.isupper() or not any(c.isupper() for c in part[1:])
                    for part in re.split("[-'’—–]",word)))

def verify_dashes(words, boxes, arr):
    # Confirme a forma do traço entre as caixas das palavras vizinhas.
    if not any(w in ('-', '‐', '‑') for w,_ in words):
        return words
    result = []
    for i,(word,score) in enumerate(words):
        if word in ('-', '‐', '‑') and 0<i<len(words)-1:
            x,y,w,h = boxes[i]
            left, right = boxes[i-1], boxes[i+1]
            height = max(6,(left[3]+right[3])/2)
            center = (left[1]+right[1])/2+height*.55
            start = max(0,int(x-height*.18))
            end = min(arr.shape[1],int(x+w+height*.18)+1)
            mask = (arr[:,start:end]<165).astype(np.uint8)
            shapes = cv2.connectedComponentsWithStats(mask)[2][1:]
            if not any(width>=max(3,.20*height) and width>=2*thick
                       and thick<=.29*height and area>=.5*width*thick
                       and abs(top+thick/2-center)<.32*height
                       and abs(start+col+width/2-x-w/2)<.4*height
                       for col,top,width,thick,area in shapes):
                continue
        result.append((word,score))
    return result

def consensus(rows, expected=''):
    # Não alinhe por posição se uma leitura juntou ou dividiu palavras.
    from collections import Counter
    sizes = Counter(len(row) for row in rows if row)
    if not sizes:
        return '', 'Linha vazia'
    size, count = sizes.most_common(1)[0]
    matching = [row for row in rows if len(row) == size]
    result = []
    issue = ''
    prior = expected.split()
    for i, column in enumerate(zip(*matching)):
        votes = Counter(word for word, score in column if valid_word(word) and score >= 25)
        if len(prior) == size and prior[i] in votes:
            votes[prior[i]] += 1
        word, n = votes.most_common(1)[0] if votes else (column[0][0], 0)
        result.append(word)
        if n < 2 or count < 2 or sum(v == n for v in votes.values()) > 1:
            issue = issue or f'Confira a palavra {i+1} ({word[:20]})'
    text = ' '.join(result)
    if text.startswith('[') and ']' not in text:
        issue = 'Colchete inicial sem fechamento • confira a primeira palavra'
    if expected and text != expected:
        issue = 'A linha mudou • confira a seleção e a prévia'
    return text, issue

def bands(image, limit):
    # Detecte as linhas pelo perfil de tinta, sem dividir a altura em partes fixas.
    ink = (color_ink(image)<180).astype(np.uint8)
    active = (ink.sum(axis=1) >= 2).astype(np.uint8)
    active = cv2.morphologyEx(active[:,None], cv2.MORPH_CLOSE, np.ones((7,1),np.uint8)).ravel()
    bounds = np.flatnonzero(np.diff(np.r_[0,active,0])).reshape(-1,2)
    parts = []
    for y,z in bounds:
        if z-y < 7:
            continue
        top, bottom = max(0,int(y)-3), min(image.height,int(z)+3)
        patch = ink[y:z]
        parts.append((image.crop((0,top,image.width,bottom)),patch))
        if len(parts) == limit:
            break
    return parts

def remove_caret(image):
    # Remova somente uma barra fina, à esquerda, mais alta que o texto.
    pixels = np.array(image)
    gray = color_ink(image)
    ink = gray<160
    xs = np.flatnonzero(ink.any(axis=0))
    if len(xs) < 10:
        return image
    x = int(xs[0])
    counts = ink.sum(axis=0)
    for i in range(x,min(x+4,len(counts))):
        if counts[i] < .68*len(gray):
            continue
        j = i+1
        while j < len(counts) and counts[j] >= .68*len(gray):
            j += 1
        rows = np.flatnonzero(ink[:,j+2:].sum(axis=1)>=2)
        if len(rows) and j-i <= 4 and counts[i] >= rows[-1]-rows[0]+5:
            pixels[:,i:j] = np.median(pixels,axis=(0,1))
            return Image.fromarray(pixels)
    return image

def same_line(a,b):
    if a is None or a.shape[1] != b.shape[1] or abs(len(a)-len(b))>20:
        return False
    # Alinhe a linha independentemente da altura do cursor.
    padded = cv2.copyMakeBorder(a,22,22,5,5,cv2.BORDER_CONSTANT,value=0)
    _,score,_,(x,y) = cv2.minMaxLoc(cv2.matchTemplate(padded,b,cv2.TM_CCORR_NORMED))
    if score < .90:
        return False
    aligned = padded[y:y+len(b),x:x+b.shape[1]]
    # Uma coincidência global pode ocultar uma palavra diferente.
    for start in range(0,b.shape[1],48):
        left = aligned[:,start:start+48]
        right = b[:,start:start+48]
        total = int(left.sum()) + int(right.sum())
        if total > 40 and 2*int((left & right).sum()) < .78*total:
            return False
    return True

def matches_upcoming(a,b):
    if same_line(a,b):
        return True
    if a is None or a.shape[1]!=b.shape[1] or abs(len(a)-len(b))>24:
        return False
    # Somente para a próxima linha já lida. Ignore a célula do cursor,
    # exigindo concordância no restante e em cada trecho com texto.
    xs = np.flatnonzero(a.any(axis=0))
    if not len(xs) or xs[-1]-xs[0]<260:
        return False
    start = int(xs[0])+int(min(44,max(32,len(a))))
    def smooth(mask):
        pad = cv2.copyMakeBorder(mask[:,start:].astype(np.float32),26,26,4,4,cv2.BORDER_CONSTANT,value=0)
        return cv2.GaussianBlur(pad,(5,5),1)
    src = smooth(a)
    dst = smooth(b)[26:-26,4:-4]
    _,score,_,(x,y) = cv2.minMaxLoc(cv2.matchTemplate(src,dst,cv2.TM_CCORR_NORMED))
    if score<.955:
        return False
    ref = src[y:y+len(dst),x:x+dst.shape[1]]
    for k in range(0,dst.shape[1],80):
        l,r = ref[:,k:k+80],dst[:,k:k+80]
        energy = np.sum(l*l)+np.sum(r*r)
        if energy>28 and 2*np.sum(l*r)<.82*energy:
            return False
    return True

def reconcile_first(text, expected, previous):
    # Confirme o restante inteiro antes de corrigir uma letra junto ao cursor.
    now, ref = text.split(), expected.split()
    if len(ref)<4 or expected == previous or not now:
        return False
    if previous and len(now)==len(ref)+1 and now[0]==previous.split()[-1]:
        now = now[1:]
    if len(now)==len(ref)+1 and now[0] in ('[','|'):
        now = now[1:]
    if now[1:] != ref[1:]:
        return False
    a,b = now[0],ref[0]
    return a==b or (len(b)>=5 and a.endswith(b[1:]) and len(b)-1<=len(a)<=len(b)+2)

# Reaproveite o motor entre as linhas, com uma instância por thread.
from concurrent.futures import ThreadPoolExecutor
line_pool = ThreadPoolExecutor(max_workers=2)
line_state = threading.local()

def dotted_edges(word, patch):
    # Confira o ponto destacado da haste antes de alterar J ou l.
    if not word or (not word.startswith('J') and not word.endswith('l')):
        return word
    ink = patch < 155
    if not ink.size or min(ink.shape)<6:
        return word
    def dotted(mask):
        cols = np.flatnonzero(mask.any(axis=0))
        gaps = np.flatnonzero(np.diff(cols)>1)
        if not len(gaps):
            return False
        glyph = mask[:,cols[0]:cols[gaps[0]]+1]
        rows = np.flatnonzero(glyph.any(axis=1))
        split = np.flatnonzero(np.diff(rows)>1)
        if len(split)!=1:
            return False
        n = split[0]+1
        height = rows[-1]-rows[0]+1
        dot = np.flatnonzero(glyph[rows[:n]].any(axis=0))
        stem = np.flatnonzero(glyph[rows[n:]].any(axis=0))
        return (height>=12 and n<=.23*height and len(rows)-n>=.5*height
                and len(dot)<=.29*height and len(stem)>=len(dot)
                and glyph.shape[1]<.8*height and np.intersect1d(dot,stem).size>0)
    if word.startswith('J') and dotted(ink):
        word = 'j'+word[1:]
    if word.endswith('l') and dotted(ink[:,::-1]):
        word = word[:-1]+'i'
    return word

def english_i(words, boxes, lang, arr):
    # Uma barra de inserção geralmente ultrapassa a linha de base do texto.
    # Verifique altura, largura e posição antes de aceitar o pronome inglês.
    if 'eng' not in lang or len(words)<2:
        return words
    if not any(w=='|' for w,_ in words):
        return words
    heights = [h for (w,_),(_,y,_,h) in zip(words,boxes) if len(w)>=2 and any(c.isalpha() for c in w)]
    bases = [y+h for (w,_),(_,y,_,h) in zip(words,boxes) if len(w)>=2 and any(c.isalpha() for c in w)]
    if not heights:
        return words
    normal, base = np.median(heights),np.median(bases)
    for i,((word,score),(x,y,width,height)) in enumerate(zip(words,boxes)):
        if word!='|' or i+1==len(words) or not words[i+1][0][:1].isalpha():
            continue
        if i>0:
            left = boxes[i-1][0]+boxes[i-1][2]
            right = boxes[i+1][0]
            if 0<right-left<2.5*normal:
                ys,xs = np.nonzero(arr[:,left:right]<140)
                if len(xs):
                    width,height = int(np.ptp(xs))+1,int(np.ptp(ys))+1
                    y = int(ys.min())
        if width<=.42*height and .58*normal<=height<=1.23*normal and abs(y+height-base)<=.28*normal:
            words[i]=('I',score)
    return words

class LineReader:
    def __init__(self, lang):
        self.lang = lang
        directory = os.path.dirname(pytesseract.pytesseract.tesseract_cmd)
        if not directory:
            raise OSError('Tesseract externo')
        dll = ctypes.CDLL(os.path.join(directory,'libtesseract-5.dll'))
        self.dll = dll
        ptr, num, string = ctypes.c_void_p, ctypes.c_int, ctypes.c_char_p
        def bind(name, result, *args):
            func = getattr(dll,name)
            func.restype, func.argtypes = result, args
            return func
        create = bind('TessBaseAPICreate',ptr)
        self.delete = bind('TessBaseAPIDelete',None,ptr)
        init = bind('TessBaseAPIInit3',num,ptr,string,string)
        mode = bind('TessBaseAPISetPageSegMode',None,ptr,num)
        self.set_image = bind('TessBaseAPISetImage',None,ptr,ptr,num,num,num,num)
        self.tsv = bind('TessBaseAPIGetTsvText',ptr,ptr,num)
        self.free = bind('TessDeleteText',None,ptr)
        self.handle = create()
        if not self.handle or init(self.handle,(os.environ.get('TESSDATA_PREFIX') or os.path.join(directory, 'tessdata')).encode(),lang.encode()):
            raise OSError('Modelo de OCR indisponível')
        mode(self.handle,7)

    def __del__(self):
        if getattr(self,'handle',None):
            self.delete(self.handle)

    def scan(self, arr):
        arr = np.ascontiguousarray(arr,dtype=np.uint8)
        h,w = arr.shape
        self.set_image(self.handle,arr.ctypes.data,w,h,1,w)
        data = self.tsv(self.handle,0)
        if not data:
            raise OSError('OCR sem resultado')
        try:
            words, boxes = [], []
            for line in ctypes.string_at(data).decode('utf8').splitlines():
                fields = line.split('\t',11)
                if len(fields)==12 and fields[0]=='5' and fields[11].strip():
                    x,y,width,height = map(int,fields[6:10])
                    word = unicodedata.normalize('NFC',fields[11].strip())
                    word = dotted_edges(word,arr[y:y+height,x:x+width])
                    words.append((word,float(fields[10])))
                    if word=='|':
                        # A caixa do Tesseract às vezes inclui o espaço ao redor.
                        ys,xs=np.nonzero(arr[y:y+height,x:x+width]<145)
                        if len(xs):
                            x,y = x+int(xs.min()),y+int(ys.min())
                            width,height = int(np.ptp(xs))+1,int(np.ptp(ys))+1
                    boxes.append((x,y,width,height))
            return verify_dashes(english_i(words,boxes,self.lang,arr),boxes,arr)
        finally:
            self.free(data)

def scan_line(arr,lang):
    try:
        reader = getattr(line_state,'reader',None)
        if reader is None or reader.lang!=lang:
            reader = line_state.reader = LineReader(lang)
        return reader.scan(arr)
    except (OSError, AttributeError, ValueError):
        rows = scan_rows(arr,lang,7)
        return rows[0] if len(rows)==1 else []


def retry_initial(image, lang, rows):
    # Releia os pixels originais sem o realce de cor do OCR principal.
    # O canal com menor variação entre fundo e destaque preserva o traço.
    rgb = np.asarray(image)
    gray = cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY)
    bright = np.median(gray)>127
    channel = rgb.max(axis=2) if bright else 255-rgb.min(axis=2)
    if not bright:
        gray = 255-gray
    variants = []
    for plane in (channel,gray):
        plane = cv2.normalize(plane,None,0,255,cv2.NORM_MINMAX)
        _,v = cv2.threshold(plane,0,255,cv2.THRESH_BINARY+cv2.THRESH_OTSU)
        # Remova uma barra estreita somente quando mais alta que o corpo do texto.
        ink = v<128
        xs = np.flatnonzero(ink.any(axis=0))
        if len(xs)>12:
            x = int(xs[0])
            yr = np.flatnonzero(ink[:,x+9:].sum(axis=1)>1)
            if len(yr):
                for j in range(x,min(x+4,v.shape[1])):
                    if ink[:,j].sum()>yr[-1]-yr[0]+4:
                        v[:,j]=255
        v = cv2.copyMakeBorder(v,10,10,14,14,cv2.BORDER_CONSTANT,value=255)
        variants.append(cv2.resize(v,None,fx=2,fy=2,interpolation=cv2.INTER_CUBIC))
    extra = list(line_pool.map(scan_line,variants,(lang,lang)))
    clean, problem = consensus(extra)
    if problem or not clean:
        return None
    # Só aceite a nova leitura se o restante da linha continuar igual.
    for row in rows:
        words = [w for w,_ in row]
        if words and words[0] in ('[','|'):
            words = words[1:]
        if words and words[1:]==clean.split()[1:]:
            return clean
    return None

def check_spacing(crop, text):
    # Confirme a grade de uma fonte monoespaçada antes de ajustar os espaços.
    if any(w in ('-', '‐', '‑', '–', '—') for w in text.split()):
        return text
    if len(text)<25 or text.count(' ')<3:
        return text
    ink = color_ink(crop)<145
    projection = ink.sum(axis=0)
    xs = np.flatnonzero(projection)
    if len(xs)<20:
        return text
    letters = text.replace(' ','')
    left,right = xs[0],xs[-1]+1
    span = right-left
    options = []
    for count in range(len(text)-2,len(text)+3):
        step = span/(count-.2)
        if step<7:
            continue
        for shift in (-.25,-.1,.05):
            edges = np.rint(left+step*(np.arange(count+1)+shift)).astype(int).clip(0,len(projection))
            # Os limites das células devem passar entre os traços.
            if np.mean(projection[edges[1:-1].clip(0,len(projection)-1)]==0)<.83:
                continue
            a = np.rint(edges[:-1]+step*.14).astype(int)
            b = np.rint(edges[1:]-step*.14).astype(int)
            sums = np.r_[0,projection.cumsum()]
            filled = (sums[b]-sums[a])>1
            if filled.sum()!=len(letters) or not filled[0] or not filled[-1]:
                continue
            if any((~filled[:-1]) & (~filled[1:])):
                continue
            chars = iter(letters)
            candidate = []
            for i,active in enumerate(filled):
                ch = next(chars) if active else ' '
                if ch=='-':
                    tile=ink[:,edges[i]:edges[i+1]]
                    ys=np.flatnonzero(tile.any(axis=1))
                    if len(ys) and len(ys)<step*.28 and tile.sum(axis=1).max()>=.88*step:
                        ch='—'
                candidate.append(ch)
            candidate = ''.join(candidate)
            if SequenceMatcher(None,text,candidate,autojunk=False).ratio()>=.94:
                options.append(candidate)
    if options and len(set(options))==1:
        return options[0]
    return text

def check_initial_quote(image,lang,text):
    # A barra pode encobrir a primeira aspa, sobretudo em fontes pequenas.
    if not image.info.get('initial_bar') or image.info.get('resumed'):
        return text
    first,space,rest = text.partition(' ')
    token = first.rstrip('.,;:!?')
    if len(token)<3 or not token[:-1].isalpha():
        return text
    quote = token[-1]
    opening = {"'":"'",'’':'‘','"':'"','”':'“'}.get(quote)
    if not opening or opening in rest or quote in rest:
        return text
    # Não complete possessivos ingleses como teachers' e James'.
    if quote in ("'",'’') and 'eng' in lang and token[-2].lower()=='s':
        return text
    return opening+text

def read_line(image, lang, enhance):
    text,status,issue = recognize_line(image,lang,enhance)
    if text and not issue:
        text = check_initial_quote(image,lang,text)
        adjusted = check_spacing(image,text)
        if adjusted!=text and all(valid_word(w) for w in adjusted.split()):
            return adjusted, f'{len(adjusted.split())} palavras • Espaços conferidos', ''
    return text,status,issue

def verify_small_words(image, lang, text, attempts):
    # Reavalie apenas posições incertas. A pontuação deve permanecer igual.
    words = text.split()
    rows = [row for row in attempts if len(row)==len(words)]
    if not rows or not words:
        return text, 0
    uncertain = []
    for i,word in enumerate(words):
        if not 1 <= sum(c.isalpha() for c in word) <= 6:
            continue
        support = [r[i][1] for r in rows if r[i][0]==word]
        if support and max(support)<80:
            uncertain.append((i,float(np.mean(support))))
    if not uncertain:
        return text, 0
    gray = cv2.cvtColor(np.asarray(image),cv2.COLOR_RGB2GRAY)
    if np.median(gray)<128:
        gray = 255-gray
    def enlarge(a):
        v = cv2.copyMakeBorder(a,6,6,4,4,cv2.BORDER_CONSTANT,value=int(np.median(a)))
        return cv2.resize(v,None,fx=3,fy=3,interpolation=cv2.INTER_CUBIC)
    checks = list(line_pool.map(scan_line,(enlarge(color_ink(image)),enlarge(gray)),(lang,lang)))
    if all(len(r)==len(words) for r in checks):
        for i,baseline in uncertain:
            candidate,score = checks[0][i]
            other,quality = checks[1][i]
            if candidate!=other or not valid_word(candidate) or min(score,quality)<45:
                continue
            if (score+quality)/2 < baseline+10:
                continue
            old = words[i]
            changes = [j for j,(a,b) in enumerate(zip(old,candidate)) if a!=b]
            if len(old)==len(candidate) and len(changes)==1:
                j=changes[0]
                if old[j].isalpha() and candidate[j].isalpha():
                    words[i]=candidate
    return ' '.join(words), 2

def recognize_line(image, lang, enhance):
    if image.info.get('single_dark'):
        gray = cv2.cvtColor(np.asarray(image),cv2.COLOR_RGB2GRAY)
        delta = gray.astype(np.float32)-np.median(gray)-10
        def variant(level,scale):
            v = np.clip(255-delta*(255/level),0,255).astype(np.uint8)
            v = cv2.copyMakeBorder(v,8,8,10,10,cv2.BORDER_CONSTANT,value=255)
            return cv2.resize(v,None,fx=scale,fy=scale,interpolation=cv2.INTER_CUBIC)
        shots = list(line_pool.map(scan_line,(variant(48,1),variant(75,1.5)),(lang,lang)))
        text,issue = consensus(shots)
        if issue or text.startswith(('[','|')):
            shots.append(line_pool.submit(scan_line,variant(110,2),lang).result())
            text,issue = consensus(shots)
        if text and not issue:
            extra = 0
            if enhance:
                rows = np.flatnonzero((delta>20).sum(axis=1)>=2)
                if len(rows) and rows[-1]-rows[0]+1<=20:
                    tight = image.crop((0,max(0,int(rows[0])-3),image.width,int(rows[-1])+4))
                    text,extra = verify_small_words(tight,lang,text,shots)
            return text, f'''{len(text.split())} {'palavra' if len(text.split())==1 else 'palavras'} • {len(shots)+extra} leituras''', ''

    arr, marked = prepare_image(remove_caret(image), enhance)
    small = cv2.resize(arr,None,fx=.75,fy=.75,interpolation=cv2.INTER_AREA)
    native = cv2.resize(arr,None,fx=.5,fy=.5,interpolation=cv2.INTER_AREA) if enhance and arr.shape[0]>=64 else arr
    if enhance and lang=='eng' and image.height<=24:
        # Amplie letras pequenas antes da leitura para separar acentos e apóstrofos.
        native = cv2.resize(arr,None,fx=2,fy=2,interpolation=cv2.INTER_CUBIC)
        small = cv2.resize(arr,None,fx=1.5,fy=1.5,interpolation=cv2.INTER_CUBIC)
    attempts = list(line_pool.map(scan_line,(native,small),(lang,lang)))
    text, warning = consensus(attempts)
    if warning or any(score<55 for row in attempts for _,score in row):
        attempts.append(line_pool.submit(scan_line,arr if native is not arr else cv2.threshold(arr,0,255,cv2.THRESH_BINARY+cv2.THRESH_OTSU)[1],lang).result())
        text, warning = consensus(attempts)
    if warning and not marked:
        # A ampliação pode juntar duas palavras. Compare com o recorte sem ampliação.
        gray = cv2.cvtColor(np.asarray(image),cv2.COLOR_RGB2GRAY)
        if np.mean(gray)<128:
            gray = 255-gray
        if np.ptp(gray)>12:
            gray = cv2.copyMakeBorder(gray,10,10,10,10,0,value=255)
            natural = list(line_pool.map(scan_line,(gray,cv2.resize(gray,None,fx=1.5,fy=1.5,interpolation=cv2.INTER_CUBIC)),(lang,lang)))
            alternate, issue = consensus(natural)
            if issue:
                alternate, issue = consensus(attempts+natural)
            if not issue and SequenceMatcher(None,text,alternate).ratio()>.85:
                text,warning = alternate,''
    if warning and '-' in text and not marked:
        # Resolva divergências de traço somente quando o restante coincide.
        normalized = [[(w.replace('—-','-').replace('-—','-').replace('—','-'),score) for w,score in row] for row in attempts]
        plain, issue = consensus(normalized)
        if not issue and plain==text.replace('—','-') and '—' in check_spacing(image,plain):
            text,warning = check_spacing(image,plain),''
    if marked or (warning and (text.startswith(('[','|')) or 'palavra 1 (' in warning)):
        repaired = retry_initial(image,lang,attempts)
        if repaired:
            text, warning, marked = repaired, '', False
    extra_reads = 0
    if enhance and not warning and not marked and image.height<=26:
        text,extra_reads = verify_small_words(image,lang,text,attempts)
    if marked or underlined(image):
        warning = 'Marcação na linha • confira a linha atual'
    unit = 'palavra' if len(text.split())==1 else 'palavras'
    return text, f'{len(text.split())} {unit} • {len(attempts)+extra_reads} leituras', warning

def read_screen(image, lang, enhance, words_only, limit=3, follow=False):
    if words_only:
        position,parts = cursor_parts(bands(image,limit)) if follow else (None,[])
        if not position:
            parts = list_parts(image,limit)
        elif position[2]=='end':
            return '', 'Cursor no fim da linha', ''
        if not parts:
            return '', 'Aguardando texto', ''
        return read_line(parts[0][0], lang, enhance)
    arr, _ = prepare_image(image, enhance)
    rows = scan_rows(arr, lang)
    text = '\n'.join(' '.join(w for w,c in row) for row in rows)
    scores = [c for row in rows for w,c in row]
    avg = sum(scores)/max(1,len(scores))
    warning = ''
    if text.startswith('[') and ']' not in text:
        warning = 'Colchete inicial sem fechamento • confira a primeira palavra'
    if underlined(image) or (scores and avg<70):
        warning = 'Texto incerto ou já digitado • use Lista e selecione apenas o texto'
    return text, f'{len(scores)} palavras • Confiança média: {avg:.1f}%', warning

def stable_frame(image, previous):
    gray = color_ink(image)
    if previous is None or previous.shape != gray.shape:
        return gray, False
    # Ignore pequenas variações do cursor, mas aguarde a rolagem terminar.
    return gray, np.mean(cv2.absdiff(gray, previous) > 35) < .003

class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title('SmartOCR 4.3 • Brave')
        self.direct = False
        self.once = False
        self.target = None
        self.pending = ''
        self.browser_queue = ''
        self.queue_lock = threading.Lock()
        self.last_poll = 0.0
        self.sent_count = 0
        self.capture_count = 0
        self.server = None
        self.browser_mode = False
        self.writer_id = None
        self.writer = None
        self.writer_window = None
        self.geometry('980x704')
        self.minsize(850, 660)
        self.region = None
        self.busy = False
        self.timer_id = None
        self.timer_active = False
        self.session = 0
        self.last_text = None
        self.last_image = None
        self.log_path = None
        self.bind_all("<F8>", lambda e: self.stop_timer())
        self.monitor = None
        self.monitor_tick = None
        self.monitor_requested = False
        self.build_interface()

    def build_interface(self):
        bg, panel, field = '#0C111A', '#151E2C', '#202D40'
        mint, white, muted = '#5DE4C4', '#F2F6FC', '#AABCD0'
        self.configure(fg_color=bg)
        self.follow_cursor = ctk.BooleanVar(value=True)
        self.cursor_position = None
        self.cursor_seen = False
        self.cursor_wait = None
        self.cursor_end = None
        self.resuming = False
        self.leading_space = False
        self.words = ctk.BooleanVar(value=True)
        self.auto_log = ctk.BooleanVar(value=False)
        self.separate = ctk.BooleanVar(value=False)
        self.list_mode = False

        def row(parent):
            return ctk.CTkFrame(parent, fg_color='transparent', corner_radius=0)
        def label(parent, text, size=14, color=white, bold=False, **kw):
            return ctk.CTkLabel(parent, text=text, height=22, text_color=color,
                                font=('Segoe UI', size, 'bold' if bold else 'normal'), **kw)
        def button(parent, text, cmd, style='normal', width=90, height=35):
            color, hover, ink = {
                'normal': (field, '#304360', white),
                'primary': (mint, '#87F0D8', '#08221F'),
                'accent': ('#173B3D', '#245053', mint),
                'stop': ('#392431', '#523041', '#FFABC1'),
                'flat': ('transparent', field, muted)
            }[style]
            return ctk.CTkButton(parent,text=text,command=cmd,width=width,height=height,
                corner_radius=8,fg_color=color,hover_color=hover,text_color=ink,
                font=('Segoe UI',13,'bold'))
        def choice(parent, values, default, width=122, command=None):
            widget = ctk.CTkOptionMenu(parent, values=values, command=command,
                width=width, height=34, dynamic_resizing=False, corner_radius=8,
                fg_color=field, button_color='#293A50',button_hover_color='#39526E',
                dropdown_fg_color=field,dropdown_hover_color='#354B66', text_color=white,
                font=('Segoe UI',14))
            widget.set(default)
            return widget
        def toggle(parent, text, var=None):
            return ctk.CTkSwitch(parent, text=text, variable=var, switch_width=36,
                switch_height=20, progress_color=mint, fg_color='#405169',
                button_color=white,button_hover_color='#CFE5FF',text_color=white,
                font=('Segoe UI',14))
        def card(parent):
            return ctk.CTkFrame(parent,fg_color=panel,corner_radius=15,
                                border_color='#243144',border_width=1)
        def line(parent, top=10):
            bar=row(parent)
            bar.pack(fill='x',padx=20,pady=(top,0))
            return bar
        def section(parent, title):
            label(parent,title,18,white,True).pack(anchor='w',padx=20,pady=(16,0))

        header=row(self)
        header.pack(fill='x',padx=24,pady=(17,15))
        logo=ctk.CTkFrame(header,width=46,height=46,corner_radius=12,fg_color=mint)
        logo.pack(side='left')
        label(logo,'[T]',21,'#092725',True).place(relx=.5,rely=.48,anchor='center')
        name=row(header)
        name.pack(side='left',padx=12)
        label(name,'SmartOCR',24,white,True).pack(anchor='w')
        label(name,'Reconhecimento de texto local',12,muted).pack(anchor='w')
        button(header,'Benchmark privado',self.open_benchmark,width=158).pack(side='right')
        button(header,'Abrir editor',self.open_writer,'flat',112).pack(side='right',padx=8)

        self.monitor_btn=button(header,'Visor ao vivo',self.toggle_monitor,'accent',124)
        self.monitor_btn.pack(side='right')
        footer=row(self)
        footer.pack(side='bottom',fill='x',padx=26,pady=(9,12))
        label(footer,'SmartOCR   /   4.3',12,muted).pack(side='left')
        self.watermark=label(footer,'criado por arenaswar',13,'#96B7BA',True)
        self.watermark.pack(side='right')

        body=row(self)
        body.pack(fill='both',expand=True,padx=24)
        body.grid_columnconfigure(1,weight=1)
        body.grid_rowconfigure(0,weight=1)
        side=card(body)
        side.grid(row=0,column=0,sticky='nsew',padx=(0,16))
        main=row(body)
        main.grid(row=0,column=1,sticky='nsew')
        section(side,'Captura')
        bar=line(side,14)
        label(bar,'Idioma',14,muted).pack(side='left')
        self.lang=choice(bar,['por','eng','por+eng'],'por')
        self.lang.pack(side='right')
        self.enhance=toggle(side,'Melhorar imagem')
        self.enhance.pack(anchor='w',padx=20,pady=(14,0))
        self.enhance.select()
        bar=line(side,12)
        toggle(bar,'Lista',self.words).pack(side='left')
        self.line_count=choice(bar,['1 linha','2 linhas','3 linhas'],'3 linhas',command=lambda _:self.words.set(True))
        self.line_count.pack(side='right')
        toggle(side,'Seguir cursor',self.follow_cursor).pack(anchor='w',padx=20,pady=(10,0))
        self.select_btn=button(side,'Selecionar área',self.select_area,'accent',252,39)
        self.select_btn.pack(fill='x',padx=20,pady=(16,0))
        ctk.CTkFrame(side,fg_color='#2A384B',height=1).pack(fill='x',padx=20,pady=(19,0))
        section(side,'Destino')
        self.destination=choice(side,['Brave','Editor local','Benchmark HTTP'],'Brave',252)
        self.destination.pack(fill='x',padx=20,pady=(12,0))
        toggle(side,'Espaço entre capturas',self.separate).pack(anchor='w',padx=20,pady=(14,0))
        toggle(side,'Gravar TXT',self.auto_log).pack(anchor='w',padx=20,pady=(12,0))
        button(side,'Digitar uma vez no Brave',lambda:self.start_timer(True),width=252,height=39).pack(fill='x',padx=20,pady=(16,0))
        label(side,'No Brave, clique no campo de destino durante a espera.',13,muted,
              wraplength=247,justify='left').pack(anchor='w',padx=20,pady=(12,15))

        session=card(main)
        session.pack(fill='x')
        bar=line(session,15)
        label(bar,'Captura contínua',18,white,True).pack(side='left')
        self.timer_label=ctk.CTkLabel(bar,text='00:00',font=('Consolas',22,'bold'),text_color=mint)
        self.timer_label.pack(side='right')
        settings=line(session,10)
        for i,title in enumerate(('Iniciar em','Duração (s)','Caracteres/s')):
            settings.grid_columnconfigure(i,weight=1,uniform='inputs')
            pad=(0,10) if i<2 else 0
            label(settings,title,13,muted).grid(row=0,column=i,sticky='w',padx=pad,pady=(0,5))
            if i==0:
                widget=self.start_delay=choice(settings,['1 s','3 s','5 s','10 s'],'5 s',96)
            else:
                widget=ctk.CTkEntry(settings,width=96,height=34,corner_radius=8,
                    fg_color=field,border_width=1,border_color='#35465B',text_color=white,font=('Segoe UI',14))
                widget.insert(0,'60' if i==1 else '25')
                if i==1:
                    self.duration=widget
                else:
                    self.speed=widget
            widget.grid(row=1,column=i,sticky='ew',padx=pad)
        actions=line(session,15)
        button(actions,'Parar (F8)',self.stop_timer,'stop',125,39).pack(side='right',padx=(10,0))
        button(actions,'Iniciar captura',self.start_timer,'primary',160,39).pack(fill='x',expand=True)
        actions.pack_configure(pady=(15,18))

        preview=card(main)
        preview.pack(fill='both',expand=True,pady=(15,0))
        bar=line(preview,15)
        label(bar,'Prévia do texto',18,white,True).pack(side='left')
        button(bar,'Limpar',lambda:self.output.delete('1.0','end'),'flat',65,30).pack(side='right')
        self.status=label(preview,'Selecione uma região da tela.',13,muted,anchor='w',justify='left',wraplength=420)
        self.status.pack(fill='x',padx=20,pady=(3,8))
        tools=row(preview)
        tools.pack(side='bottom',fill='x',padx=20,pady=(3,16))
        button(tools,'Copiar texto',self.copy,'accent',111).pack(side='left')
        button(tools,'Salvar TXT',self.save,width=102).pack(side='left',padx=8)
        button(tools,'Abrir TXT no Notepad',self.open_log,'flat',160).pack(side='right')
        self.connection=label(preview,'Capturas contínuas: 0',12,muted,anchor='w',justify='left',wraplength=420)
        self.connection.pack(side='bottom',fill='x',padx=20,pady=(6,7))
        self.output=ctk.CTkTextbox(preview, font=('Segoe UI',17),wrap='word',
            fg_color='#0D1520',border_color='#2A3A50',border_width=1,corner_radius=10,
            text_color=white,scrollbar_button_color='#364D66',height=80,border_spacing=12)
        self.output.pack(fill='both',expand=True,padx=20)
        def fit(event):
            if event.width>100:
                for widget in (self.status,self.connection):
                    widget.configure(wraplength=max(260,int(event.width/self._get_window_scaling())-50))
        preview.bind('<Configure>',fit,add='+')
        self.after(500,self.check_connection)

    def toggle_monitor(self):
        if self.monitor is not None:
            self.close_monitor()
            return
        if not self.region:
            self.monitor_requested = True
            self.select_area()
            return
        self.open_monitor()

    def close_monitor(self):
        self.monitor_requested = False
        if self.monitor_tick is not None:
            self.after_cancel(self.monitor_tick)
            self.monitor_tick = None
        if self.monitor is not None:
            self.monitor_stop.set()
            self.monitor.destroy()
            self.monitor = None
        self.monitor_btn.configure(text='Visor ao vivo')

    def open_monitor(self):
        import queue
        if self.monitor is not None or not self.region:
            return
        region = self.region.copy()
        left,top = region['left'],region['top']
        right,bottom = left+region['width'],top+region['height']
        sw,sh = self.winfo_screenwidth(),self.winfo_screenheight()
        # Reserve a moldura e a barra de título fora do retângulo de captura.
        spaces = [(18,48,sw-36,top-68),(18,bottom+46,sw-36,sh-bottom-108),
                  (18,48,left-38,sh-110),(right+20,48,sw-right-38,sh-110)]
        options = [(x,y,min(w,780),min(h,300)) for x,y,w,h in spaces if w>=320 and h>=110]
        if not options:
            self.monitor_requested=False
            self.status.configure(text='Sem espaço para o visor. Selecione uma área menor.')
            return
        x,y,width,height=max(options,key=lambda r:r[2]*r[3])
        height=min(height,max(125,round(region['height']*(width-16)/region['width'])+52))
        # Dê preferência ao canto livre mais distante da área de trabalho do app.
        ax,ay=self.winfo_rootx(),self.winfo_rooty()
        def overlap_area(pos):
            px,py=pos
            return (max(0,min(px+width,ax+self.winfo_width())-max(px,ax))
                    *max(0,min(py+height,ay+self.winfo_height())-max(py,ay)))
        positions=[]
        for px,py,pw,ph in spaces:
            if pw>=width and ph>=height:
                positions.extend([(px+pw-width,py+ph-height),(px+pw-width,py),(px,py)])
        x,y=min(positions,key=overlap_area)
        win=self.monitor=tk.Toplevel(self)
        win.withdraw()
        win.title('SmartOCR  •  Visor ao vivo')
        win.configure(bg='#0C111A')
        win.geometry(f'{width}x{height}+{x}+{y}')
        win.resizable(False,False)
        win.attributes('-topmost',True)
        win.protocol('WM_DELETE_WINDOW',self.close_monitor)
        head=tk.Frame(win,bg='#151E2C')
        head.pack(fill='x')
        live=tk.Label(head,text='●  AO VIVO',bg='#151E2C',fg='#5DE4C4',font=('Segoe UI',10,'bold'))
        live.pack(side='left',padx=10,pady=5)
        tk.Label(head,text=f"{region['width']} × {region['height']} px",bg='#151E2C',
                 fg='#AABCD0',font=('Segoe UI',10)).pack(side='right',padx=10)
        view=tk.Label(win,bg='#0C111A',fg='#AABCD0',text='Preparando imagem…',borderwidth=0)
        view.pack(fill='both',expand=True,padx=6,pady=6)
        self.monitor_btn.configure(text='Fechar visor')
        self.monitor_requested=False
        win.deiconify()
        stop=self.monitor_stop=threading.Event()
        frames=queue.Queue(maxsize=1)
        def overlaps():
            if self.monitor is not win or not win.winfo_ismapped():
                return False
            a,b=win.winfo_rootx(),win.winfo_rooty()
            return (a-10<right and b-40<bottom and a+win.winfo_width()+10>left
                    and b+win.winfo_height()+10>top)
        def moved(event):
            if event.widget is win and overlaps():
                win.geometry(f'+{x}+{y}')
        win.bind('<Configure>',moved)
        self.monitor_overlaps=overlaps
        def stream():
            try:
                with mss.mss() as cap:
                    while not stop.is_set():
                        if frames.empty():
                            shot=cap.grab(region)
                            frame=Image.frombytes('RGB',shot.size,shot.rgb)
                            frame.thumbnail((width-14,height-46),Image.Resampling.BILINEAR)
                            frames.put_nowait(frame)
                        stop.wait(.12)
            except Exception:
                if frames.empty():
                    frames.put_nowait(None)
        def render():
            if self.monitor is not win:
                return
            self.monitor_tick=None
            if not frames.empty() and not overlaps():
                frame=frames.get_nowait()
                if frame is None:
                    live.configure(text='●  SEM SINAL',fg='#FFABC1')
                    view.configure(image='',text='Feche o visor e abra novamente.')
                    return
                view.photo=ImageTk.PhotoImage(frame,master=win)
                view.configure(image=view.photo,text='')
            self.monitor_tick=self.after(90,render)
        threading.Thread(target=stream,daemon=True).start()
        render()

    def check_connection(self):
        connected = time.monotonic() - self.last_poll < 3
        if self.destination.get() != 'Benchmark HTTP' or self.timer_active and self.direct:
            self.connection.configure(text=f'Capturas contínuas: {self.capture_count}')
        else:
            self.connection.configure(text=f'Benchmark: {"conectado" if connected else "desconectado"} | Capturas: {self.capture_count} | Caracteres entregues ao HTTP: {self.sent_count} | Fila: {len(self.pending)+len(self.browser_queue)}')
        self.after(500, self.check_connection)

    def start_timer(self, once=False):
        if self.timer_active:
            return
        try:
            duration = 86400 if once else int(self.duration.get())
            rate = int(self.speed.get())
            if not 1 <= rate <= 200:
                raise ValueError()
            if not 1 <= duration <= 86400:
                raise ValueError()
        except ValueError:
            messagebox.showerror('Temporizador', 'Informe duração de 1 a 86400 segundos e velocidade de 1 a 200 caracteres/s.')
            return
        if self.busy or (not once and self.region is None):
            messagebox.showinfo('Captura', 'Selecione uma região e aguarde o OCR inicial.')
            return
        self.once = once
        self.list_mode = self.words.get() and not once
        self.direct = once or self.destination.get() == 'Brave'
        self.browser_mode = not once and self.destination.get() == 'Benchmark HTTP'
        self.target = None
        self.pending = clean_text(self.output.get('1.0', 'end-1c')) if once else ''
        if once and not self.pending:
            messagebox.showinfo('Brave', 'Selecione uma área ou escreva na prévia primeiro.')
            return
        from datetime import datetime
        self.cursor_position = None
        self.cursor_seen = False
        self.cursor_wait = None
        self.cursor_end = None
        self.resuming = False
        self.leading_space = False
        self.limit = int(self.line_count.get()[0])
        self.cache = {}
        self.row_index = 0
        self.previous_patch = None
        self.prefetching = False
        self.log_path = None
        if not once and self.auto_log.get():
            self.log_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'transcricao_' + datetime.now().strftime('%Y%m%d_%H%M%S_%f') + '.txt')
        try:
            if self.log_path:
                with open(self.log_path, 'w', encoding='utf-8'):
                    pass
        except OSError as e:
            messagebox.showerror('Arquivo', str(e))
            return
        if self.browser_mode and time.monotonic() - self.last_poll >= 3:
            messagebox.showerror('Benchmark', 'Abra o benchmark pelo botão do SmartOCR e aguarde a conexão. Não use o HTML antigo.')
            return
        self.session += 1
        self.sent_count = 0
        self.capture_count = 0
        self.last_text = None
        self.last_image = None
        self.frame = None
        self.retries = 0
        self.retry_at = 0
        self.seen = set()
        self.last_browser_text = None
        self.rate = rate
        with self.queue_lock:
            self.browser_queue = ''
        if not self.browser_mode and not self.direct:
            self.open_writer()
            self.writer.delete('1.0', 'end')
        if self.writer_window is not None:
            self.writer_window.withdraw()
        self.timer_active = True
        self.select_btn.configure(state='disabled')
        self.iconify()
        self.begin_at = time.monotonic() + int(self.start_delay.get().split()[0])
        self.end_at = self.begin_at + duration
        self.tick_timer()

    def tick_timer(self):
        if not self.timer_active:
            return
        import math
        now = time.monotonic()
        if os.name == 'nt' and ctypes.windll.user32.GetAsyncKeyState(0x77) & 0x8000:
            self.stop_timer()
            return
        if now < self.begin_at:
            self.timer_label.configure(text=f'Início em {math.ceil(self.begin_at-now)} s')
        elif now < self.end_at:
            if self.direct:
                if self.target is None:
                    self.target = brave_window()
                    if not self.target:
                        self.stop_timer('Ative o Brave e clique no campo durante a espera')
                        return
                    if self.once:
                        self.write_next()
                        if not self.timer_active:
                            return
                if self.interrupted():
                    return
            if self.browser_mode and now - self.last_poll > 5:
                self.stop_timer('Conexão perdida')
                return
            if not self.once and not self.busy and (not (self.browser_mode or self.direct) or (not self.pending and self.writer_id is None and not self.browser_queue)):
                self.capture_live()
            remaining = math.ceil(self.end_at-now)
            self.timer_label.configure(text=f'{remaining//60:02d}:{remaining%60:02d}')
        else:
            self.stop_timer('Tempo encerrado')
            return
        if self.timer_active:
            delay = 25 if self.list_mode and not self.pending else 80
            self.timer_id = self.after(delay, self.tick_timer)

    def stop_timer(self, label='Interrompido'):
        if not self.timer_active:
            return
        self.timer_active = False
        if self.writer_id is not None:
            self.after_cancel(self.writer_id)
            self.writer_id = None
        self.pending = ''
        with self.queue_lock:
            self.browser_queue = ''
        if self.writer_window is not None and not self.browser_mode and not self.direct:
            self.writer_window.deiconify()
        if self.timer_id is not None:
            self.after_cancel(self.timer_id)
            self.timer_id = None
        self.timer_label.configure(text='00:00')
        self.session += 1
        self.select_btn.configure(state="normal" if not self.busy else "disabled")
        self.deiconify()
        if self.direct:
            self.status.configure(text=f'{label} • {self.sent_count} caracteres enviados ao Brave')
            return
        self.status.configure(text=label)

    def select_area(self):
        if self.busy or self.timer_active:
            return
        if self.monitor is not None:
            self.close_monitor()
            self.monitor_requested = True
        self.withdraw()
        self.after(350, self.overlay)

    def overlay(self):
        try:
            with mss.mss() as s:
                mon = s.monitors[1]
                shot = s.grab(mon)
                image = Image.frombytes('RGB', shot.size, shot.rgb)
            win = tk.Toplevel(self)
            win.overrideredirect(True)
            win.geometry(f"{mon['width']}x{mon['height']}{mon['left']:+d}{mon['top']:+d}")
            win.attributes('-topmost', True)
            canvas = tk.Canvas(win, highlightthickness=0, cursor='crosshair')
            canvas.pack(fill='both', expand=True)
            photo = ImageTk.PhotoImage(image)
            canvas.image = photo
            canvas.create_image(0, 0, image=photo, anchor='nw')
            canvas.create_text(20, 20, anchor='nw', text='Arraste para selecionar • Esc cancela', fill='white', font=('Segoe UI', 18, 'bold'))
            start = [0, 0]
            rect = canvas.create_rectangle(0, 0, 0, 0, outline='#00dd88', width=3)
            def cancel(event=None):
                self.monitor_requested = False
                win.destroy()
                self.deiconify()
            def press(e):
                start[:] = [e.x, e.y]
                canvas.coords(rect, e.x, e.y, e.x, e.y)
            def move(e):
                canvas.coords(rect, *start, e.x, e.y)
            def release(e):
                x1, x2 = sorted((start[0], e.x))
                y1, y2 = sorted((start[1], e.y))
                if x2-x1 < 10 or y2-y1 < 10:
                    cancel(); return
                self.region = {"left": mon["left"]+x1, "top": mon["top"]+y1, "width": x2-x1, "height": y2-y1}
                crop = image.crop((x1, y1, x2, y2))
                win.destroy()
                self.deiconify()
                self.recognize(crop)
                if self.monitor_requested:
                    self.open_monitor()
            canvas.bind('<ButtonPress-1>', press)
            canvas.bind('<B1-Motion>', move)
            canvas.bind('<ButtonRelease-1>', release)
            win.bind('<Escape>', cancel)
            win.focus_force()
        except Exception as e:
            self.deiconify()
            messagebox.showerror('Captura', str(e))

    def prefetch(self, parts):
        if not parts or self.prefetching:
            return
        lang, enhance, session = self.lang.get(), self.enhance.get(), self.session
        self.prefetching = True
        known = dict(self.cache)
        base = self.row_index
        def deliver(index, patch, text):
            if session == self.session and self.timer_active:
                if index >= self.row_index:
                    self.cache[index] = (patch,text)
        def done():
            if session == self.session:
                self.prefetching = False
        def worker():
            try:
                for index,(crop, patch) in enumerate(parts,base):
                    if session != self.session:
                        break
                    if index in known and same_line(known[index][0],patch):
                        continue
                    text, _, warning = read_line(crop, lang, enhance)
                    if text and not warning:
                        self.after(0, deliver, index, patch, text)
            except Exception:
                # A leitura normal da primeira linha continua disponível.
                pass
            finally:
                self.after(0, done)
        threading.Thread(target=worker,daemon=True).start()

    def tracked_parts(self,image):
        ahead=self.cache.get(self.row_index)
        self.resuming=self.leading_space=False
        if not self.direct or not self.follow_cursor.get():
            return list_parts(image,self.limit,ahead,self.previous_patch)
        raw=bands(image,self.limit)
        position,parts=cursor_parts(raw)
        if position is None:
            # Aguarde o cursor piscante. Se já o vimos, não reinicie a frase.
            self.cursor_position=None
            if self.cursor_wait is None:
                self.cursor_wait=time.monotonic()
            self.last_image=None
            if time.monotonic()-self.cursor_wait>.8:
                self.status.configure(text='Aguardando cursor • inclua a barra na área selecionada.')
                self.retry_at=time.monotonic()+.08
            return []
        self.cursor_wait=None
        self.cursor_seen=True
        if self.cursor_position!=position:
            self.cursor_position=position
            self.last_image=None
            return []
        if position[2]=='end':
            # Conclua a palavra final somente uma vez e espere a página avançar.
            if self.cursor_end!=position and not self.last_text:
                self.cursor_end=position
                self.pending=' '
                self.write_next()
            return []
        self.cursor_end=None
        if not parts:
            return []
        self.resuming=parts[0][0].info.get('resumed',False)
        self.leading_space=parts[0][0].info.get('leading_space',False)
        if self.resuming:
            self.status.configure(text=f'Retomando na linha {position[0]+1} • cursor em {position[1]} px')
            # A previsão é da linha inteira. Não a use para uma linha parcial.
            self.cache.clear()
        return parts

    def capture_live(self):
        if self.monitor is not None and self.monitor_overlaps():
            self.close_monitor()
            return
        try:
            with mss.mss() as cap:
                shot = cap.grab(self.region)
                image = Image.frombytes('RGB', shot.size, shot.rgb)
            if self.list_mode:
                if time.monotonic() < self.retry_at:
                    return
                self.frame, stable = stable_frame(image, self.frame)
                if not stable:
                    return
            signature = image.tobytes()
            if signature == self.last_image:
                return
            self.last_image = signature
            if self.list_mode:
                parts = self.tracked_parts(image)
                if not parts:
                    return
                self.upcoming = parts[1:]
                self.current_patch = parts[0][1]
                crop = parts[0][0]
                self.active_crop = crop
                clean = remove_caret(crop)
                if clean is not crop:
                    cleaned = bands(clean,1)
                    if cleaned:
                        self.current_patch = cleaned[0][1]
                ahead = self.cache.get(self.row_index)
                self.confirmed = False
                if ahead and matches_upcoming(ahead[0],self.current_patch):
                    self.confirmed = True
                    self.finish(ahead[1],'Linha antecipada',True,self.session)
                    return
                if not self.resuming and self.limit != 1 and same_line(self.previous_patch,self.current_patch):
                    return
                image = crop
            self.recognize(image, live=True)
        except Exception as e:
            self.stop_timer('Erro de captura')
            messagebox.showerror('Captura', str(e))

    def recognize(self, image, live=False):
        session = self.session
        self.busy = True
        self.select_btn.configure(state='disabled')
        self.status.configure(text='Reconhecendo texto...')
        lang, enhance = self.lang.get(), self.enhance.get()
        words_only = self.list_mode if live else self.words.get()
        limit = int(self.line_count.get()[0])
        follow = self.follow_cursor.get() and self.destination.get() == 'Brave'
        def worker():
            try:
                if live and words_only:
                    text, status, warning = read_line(image,lang,enhance)
                else:
                    text, status, warning = read_screen(image, lang, enhance, words_only,limit,follow)
                self.after(0, lambda: self.finish(text, status, live, session, warning))
            except Exception as e:
                msg = str(e)
                self.after(0, lambda: self.finish(None, msg, live, session))
        threading.Thread(target=worker, daemon=True).start()

    def finish(self, text, status, live=False, session=None, warning=''):
        self.busy = False
        self.select_btn.configure(state='disabled' if self.timer_active else 'normal')
        if live:
            if not self.timer_active or session != self.session or time.monotonic() >= self.end_at:
                return
            if text is None:
                self.stop_timer('Erro de OCR')
                messagebox.showerror('OCR', status)
                return
            self.capture_count += 1
            if self.list_mode:
                try:
                    with mss.mss() as cap:
                        shot = cap.grab(self.region)
                    latest = Image.frombytes('RGB',shot.size,shot.rgb)
                    self.frame, stable = stable_frame(latest,self.frame)
                    if stable and self.direct and self.follow_cursor.get() and self.cursor_position is not None:
                        current = bands(latest,self.limit)
                        idx,x,kind = self.cursor_position
                        mark = locate_insert(current[idx][0]) if idx<len(current) else None
                        stable = mark is not None and abs(mark[0]-x)<=1
                    if not stable:
                        self.last_image = None
                        return
                except Exception as error:
                    self.stop_timer('Erro de captura')
                    messagebox.showerror('Captura', str(error))
                    return
                ahead = self.cache.get(self.row_index)
                if self.resuming:
                    ahead = None
                if ahead and not self.confirmed and not warning.startswith('Marcação'):
                    if reconcile_first(text, ahead[1], self.last_text):
                        text, warning = ahead[1], ''
                        self.confirmed = True
                        status = 'Primeira palavra confirmada pela leitura antecipada'
                if ahead and not self.confirmed and clean_text(text) != clean_text(ahead[1]):
                    # Uma leitura divergente durante a animação não deve entrar na fila.
                    if self.retries < 2:
                        self.retries += 1
                        self.last_image = None
                        self.retry_at = time.monotonic()+.04
                        return
                    if self.last_text and SequenceMatcher(None,clean_text(text),clean_text(self.last_text)).ratio()>.75:
                        self.last_image = None
                        return
                    # Não envie uma linha deslocada após esgotar as tentativas.
                    if self.limit==3 and text.split()!=ahead[1].split():
                        if ''.join(text.split())==''.join(ahead[1].split()):
                            verified = check_spacing(self.active_crop,text)
                            if verified==ahead[1]:
                                text,warning = verified,''
                            else:
                                warning = 'Espaços divergentes • confira a linha ativa'
                        elif SequenceMatcher(None,text.split(),ahead[1].split(),autojunk=False).ratio()<.8:
                            warning = 'Linha fora de sequência • confira a área selecionada' 
                if self.last_text and clean_text(text) == clean_text(self.last_text):
                    return
                if warning and self.retries < 3:
                    self.retries += 1
                    self.retry_at = time.monotonic() + .05
                    self.last_image = None
                    self.status.configure(text=f'Relendo a linha • {self.retries}/3')
                    return
            if warning:
                self.output.delete('1.0', 'end')
                self.output.insert('1.0', text)
                self.stop_timer(warning)
                return
            if text.strip() and self.is_new(text):
                try:
                    if self.log_path:
                        with open(self.log_path, 'a', encoding='utf-8') as f:
                            f.write(time.strftime('[%H:%M:%S]') + '\n' + text + '\n\n')
                    if self.direct:
                        prefix = ' ' if self.last_text and self.separate.get() else ''
                        if self.list_mode:
                            self.pending = (' ' if self.leading_space else '') + clean_text(text) + ' '
                        else:
                            self.pending = prefix + clean_text(text)
                    else:
                        self.pending += (' '.join(text.split()) + '\n') if self.browser_mode else text + '\n\n'
                    if self.list_mode:
                        self.previous_patch = self.current_patch
                        self.cache.pop(self.row_index,None)
                        self.row_index += 1
                        self.prefetch(self.upcoming)
                        self.retries = 0
                        self.frame = None
                    self.last_text = text
                    if self.writer_id is None:
                        self.write_next()
                except OSError as e:
                    self.stop_timer('Erro de gravação')
                    messagebox.showerror('Arquivo', str(e))
                    return
        self.status.configure(text=warning or status)
        if text is not None:
            self.output.delete('1.0', 'end')
            self.output.insert('1.0', text)
        else:
            messagebox.showerror('OCR', status)

    def is_new(self, text):
        normalized = ' '.join(unicodedata.normalize('NFC', text).split())
        if self.direct and self.list_mode and self.last_text and not self.confirmed and not self.resuming:
            previous = clean_text(self.last_text).casefold()
            if self.limit != 1 and SequenceMatcher(None, previous, normalized.casefold(), autojunk=False).ratio() >= .85:
                return False
        if self.direct or self.browser_mode:
            if normalized == getattr(self, 'last_browser_text', None):
                return False
            self.last_browser_text = normalized
            return True
        if normalized in self.seen:
            return False
        if any(SequenceMatcher(None, old, normalized, autojunk=False).ratio() >= 0.95 for old in self.seen):
            return False
        self.seen.add(normalized)
        return True

    def open_benchmark(self):
        import webbrowser
        if self.timer_active:
            return
        if self.server is None:
            app = self
            token = secrets.token_urlsafe(24)
            page = HTML.replace('__TOKEN__', token).encode('utf-8')
            class Handler(BaseHTTPRequestHandler):
                def do_GET(self):
                    if self.path == '/':
                        data, kind = page, 'text/html; charset=utf-8'
                    elif self.path == '/queue?token=' + token:
                        with app.queue_lock:
                            result = app.browser_queue
                            app.browser_queue = ''
                            app.sent_count += len(result.replace('\n', ''))
                            app.last_poll = time.monotonic()
                        data, kind = json.dumps({'text':result}).encode(), 'application/json' 
                    else:
                        self.send_error(404); return
                    self.send_response(200)
                    self.send_header('Content-Type', kind)
                    self.send_header('Cache-Control', 'no-store')
                    self.send_header('Content-Length', str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                def log_message(self, *args):
                    pass
            self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
            threading.Thread(target=self.server.serve_forever, daemon=True).start()
        webbrowser.open('http://127.0.0.1:%d/' % self.server.server_port)

    def open_log(self):
        if not self.log_path or not os.path.isfile(self.log_path):
            messagebox.showinfo('Transcrição', 'Marque Gravar TXT antes de iniciar uma sessão.')
            return
        subprocess.Popen(['notepad.exe', self.log_path])

    def open_writer(self):
        if self.writer_window is not None and self.writer_window.winfo_exists():
            if not self.timer_active:
                self.writer_window.deiconify()
            return
        self.writer_window = tk.Toplevel(self)
        self.writer_window.title('SmartOCR • Editor de transcrição')
        self.writer_window.geometry('700x450')
        self.writer_window.protocol('WM_DELETE_WINDOW', self.writer_window.withdraw)
        self.writer = tk.Text(self.writer_window, wrap='word', font=('Segoe UI', 15))
        self.writer.pack(fill='both', expand=True, padx=10, pady=10)
        tk.Button(self.writer_window, text='Parar (F8)', command=self.stop_timer).pack(pady=5)

    def interrupted(self):
        if user.GetForegroundWindow() != self.target:
            self.stop_timer('O Brave perdeu o foco')
            return True
        if any(user.GetAsyncKeyState(key) & 0x8000 for key in (0x77, 0x11, 0x12, 0x5B, 0x5C)):
            self.stop_timer('Interrompido')
            return True
        return False

    def write_next(self):
        self.writer_id = None
        if not self.timer_active or time.monotonic() >= self.end_at or not self.pending:
            return
        char, self.pending = self.pending[0], self.pending[1:]
        if self.direct:
            if self.interrupted():
                return
            try:
                type_char(char)
            except OSError as error:
                self.stop_timer(str(error))
                return
            self.sent_count += 1
            if self.once and not self.pending:
                self.writer_id = self.after(150, lambda: self.stop_timer('Digitação concluída') if self.timer_active and self.once and not self.pending else None)
                return
        elif self.browser_mode:
            with self.queue_lock:
                self.browser_queue += char
        else:
            self.writer.insert('end', char)
            self.writer.see('end')
        if self.pending or not self.list_mode:
            self.writer_id = self.after(max(1, round(1000/self.rate)), self.write_next)
        elif self.timer_id is not None:
            self.after_cancel(self.timer_id)
            self.timer_id = self.after(15, self.tick_timer)

    def copy(self):
        self.clipboard_clear()
        self.clipboard_append(self.output.get('1.0', 'end-1c'))
        self.status.configure(text='Texto copiado.')

    def save(self):
        path = filedialog.asksaveasfilename(defaultextension='.txt', filetypes=[('Texto', '*.txt')])
        if path:
            try:
                with open(path, 'w', encoding='utf-8') as f:
                    f.write(self.output.get('1.0', 'end-1c'))
                self.status.configure(text='Arquivo salvo.')
            except OSError as e:
                messagebox.showerror('Salvar', str(e))

if __name__ == '__main__':
    App().mainloop()




