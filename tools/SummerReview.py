"""Автономное сравнение установленной карты с сохранённой 0.12."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from SummerCover import *
from base64 import b64encode
from PIL import ImageOps
def sample(rect,scale,after):
    l,t,r,d=rect
    canvas=Image.new('RGB',(round((r-l)*scale),round((d-t)*scale)))
    for i in range(math.floor(l/64),math.ceil(r/64)):
        for j in range(math.floor(t/64),math.ceil(d/64)):
            key=rel(i,j)
            f=out/key
            if not after:
                for folder in [root/'GizelTrial/Baseline',original,prev]:
                    if (folder/key).exists():
                        f=folder/key
                        break
            n=Image.open(f).width
            size=scale*64
            if size<=n: im=Image.fromarray(mip(f,size))
            else:im=Image.open(f).convert('RGB')
            x=round((i*64-l)*scale);y=round((j*64-t)*scale)
            w,h1=canvas.size
            box=(max(0,-x),max(0,-y),min(size,w-x),min(size,h1-y))
            if size>n:
                im=im.resize((box[2]-box[0],box[3]-box[1]),Image.Resampling.BICUBIC,box=tuple(a*n/size for a in box))
            else:im=im.crop(box)
            canvas.paste(im,(max(x,0),max(y,0)))
    return canvas
def report():
    repo=Path(__file__).resolve().parents[1]
    media=repo/'media'/'0.12'
    media.mkdir(exist_ok=True,parents=True)
    data=[]
    for key,label,description,rect,scale in [
        ('roads','Дороги','Новый вариант планировщика с населёнными пунктами, реками и дорогами. Справа показан тот же участок.',None,0),
        ('relief','Высоты','Цветовые ступени рельефа и затенение рассчитаны по высотам карты. Место и масштаб совпадают.',None,0),
        ('shade','Тени Фишта','Перераспределён свет под вершиной. Защищены светлые участки льда и лес.',(360,735,397,757),64),
        ('island','Чечень','Возвращена восточная оконечность острова, которая была закрыта маской воды.',(7240,779,7520,950),8),
        ('kar','Кариохох','Летний склон и светлый скальный гребень вместо облаков и их теней. На замене шаг исходного Sentinel-2 составляет 10 м.',(4195,2187,4323,2261),16),
        ('tb','Тбау','Седловины и скалы. Затенённые участки и лес сохранены.',(4312,2191,4432,2263),16),
        ('fet','Гизель и Фетхуз','Ближние горки. Сравните открытые луга и соседние лесные склоны.',(4415,2105,4669,2255),8),
        ('el','Эльбрус','На северо-западе и востоке раскрыты гребни. Точное положение хребта Жизни не подтверждено.',(2398,1453,2800,1718),4),
        ('nw','Северо-запад','На месте белой полосы видны отроги и границы осыпей.',(2440,1473,2640,1588),8),
        ('v','Эльбрусский','Координаты с экрана 43.5891, 42.1193. Уменьшена насыщенность ярко-зелёных склонов.',(2280,1282,2450,1380),8),
        ('sea','Сочи','Кромка и плавный переход к глубокой воде у порта и пляжей.',(142,1190,265,1260),16),
        ('adler','Адлер','Побережье Большого Сочи, район аэродрома.',(298,1358,434,1448),16),
        ('f','Фишт','Гибрид летнего Sentinel-2 и детального снимка World Imagery. Текстуры 4096 × 4096.',(347,739,423,784),32),
        ('rock','Фишт крупно','Одинаковый масштаб. Новая сетка 1,40625 м на пиксель. Участок скальной стены и ледника.',(362,754,391,771),64),
        ('fort','Нарын-Кала','Внеигровой вид из DDS, C3D и TR3 с одинаковым освещением. Размеры архитектурных деталей оценочные.',None,0)]:
        row=dict(key=key,label=label,description=description)
        for after in (False,True):
            if key in ['roads','relief']:
                f=output('bmp').with_name(name+'_'+key.capitalize()+'.bmp') if after else root/'GizelTrial/Baseline'/(name+'.bmp')
                im=Image.open(f).convert('RGB').crop((3920,1668,5100,2340))
            elif rect:im=sample(rect,scale,after)
            else:im=Image.open(base/f'castle{int(after)}.jpg')
            im.thumbnail((1800,1200),Image.Resampling.LANCZOS)
            buf=io.BytesIO()
            side='after' if after else 'before'
            im.save(buf,'JPEG',quality=91,subsampling=0)
            row[side]='data:image/jpeg;base64,'+b64encode(buf.getvalue()).decode('ascii')
            if key in ('kar','el','v','roads','relief','island','sea','shade','f','fort'):
                im.thumbnail((880,520))
                im.save(media/(key+'-'+side+'.jpg'),quality=92)
        data.append(row)
    page=(repo/'tools/viewer.html').read_text('utf8')
    page=page.replace('Кавказ · Летняя карта','Кавказ · Сравнение версий').replace('/ &nbsp; 0.1.1','/ &nbsp; 0.1.1 → 0.12')
    page=page.replace("item.key==='gizel'?'До · 0.1':'До · исходник'","'До · 0.1.1'").replace('После · 0.1.1','После · 0.12')
    page=page.replace('Текстуры земли без трёхмерных объектов.','30.12.2026 · Файлы установленных карт. Для цитадели использована отрисовка C3D вне симулятора.')
    page=page.replace('</main>','<small>Изменённые данные Copernicus Sentinel-2 (2025) · Esri World Imagery и поставщики снимков · © <a style="color:inherit" href="https://www.openstreetmap.org/copyright">OpenStreetMap</a></small></main>')
    check('/*DATA*/[]' in page,'HTML')
    compiled=page.replace('/*DATA*/[]',json.dumps(data,ensure_ascii=False))
    for f in [repo/'compare.html',draft/'Caucasus-012.html']:
        f.write_text(compiled,'utf8')
    old=base/'Caucasus-012.html'
    if old.exists() and not (draft/'Trial-012.html').exists():shutil.copyfile(old,draft/'Trial-012.html')
    old.write_text(compiled,'utf8')
    im=Image.open(out/'Images/1.jpg')
    im.thumbnail((1440,810));im.save(media/'cover.jpg',quality=94)
    print('Сцен',len(data),'байт',len(compiled),[x['key'] for x in data])
if __name__=='__main__':report()
