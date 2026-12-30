"""Готовит пары снимков и автономный просмотр без сторонних библиотек JavaScript."""
from base64 import b64encode
import json
from PIL import Image
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from Paths import root, PROJECT

media = PROJECT/'media'
scenes = [
    ('map','Весь Кавказ','737 × 346 км. Общий вид из 7 680 фрагментов DDS обеих версий.',None),
    ('gizel','Гизель','Три группы светлых пятен и теней у маршрута. Слева уже летняя версия 0.1, справа исправление 0.1.1.','GizelFix'),
    ('ridge','Горный стык','Участок t077033. Сравните границу двух съёмок на склоне.','Ridge'),
    ('west','Западный Кавказ','Дополнительная съёмка в зонах с облаками и перепадами яркости.',(1190,1110,1990,1610)),
    ('main','Главный хребет','Переход между фрагментами в высокогорье. Часть снега и облачности сохраняется.',(2660,1200,3940,2080)),
    ('black','Чёрное море','Сравните цвет воды в открытом море и у берега.',(320,1620,1900,2650)),
    ('caspian','Каспий','Переходы между снимками у побережья Каспийского моря.',(6640,320,8192,1270)),
    ('sochi','Сочи','Квадрат 1,44 × 1,44 км. Шаг исходной мозаики 2,8125 м, нового покрытия 0,703125 м.','Sochi'),
    ('mirny','Мирный','Снимок местности на границе двух участков. Модели аэродрома рисуются отдельно в симуляторе.','Mirny')
]


def build():
    media.mkdir(exist_ok=True)
    records=[]
    for key,label,description,area in scenes:
        item=dict(key=key,label=label,description=description)
        for side,source in [('before','Before'),('after','Summer')]:
            if key=='gizel':
                file=root/area/('Original.jpg' if side=='before' else 'Corrected.jpg')
            elif isinstance(area,str):
                file=root/f'{area}-{source}.jpg'
            else:
                file=root/f'{source}.jpg'
            with Image.open(file) as image:
                photo=image.crop(area) if isinstance(area,tuple) else image.convert('RGB')
                photo.thumbnail((1600,1050),Image.Resampling.LANCZOS)
                if side=='before':
                    dimensions=photo.size
                elif photo.size!=dimensions:
                    raise ValueError(key)
                dest=media/f'{key}-{side}.jpg'
                photo.save(dest,quality=89,subsampling=0,optimize=True)
                item[side]='data:image/jpeg;base64,'+b64encode(dest.read_bytes()).decode('ascii')
        records.append(item)
    template=(PROJECT/'tools/viewer.html').read_text('utf8')
    path=PROJECT/'compare.html'
    path.write_text(template.replace('/*DATA*/[]',json.dumps(records,ensure_ascii=False)),'utf8')
    print(len(records),'пар, HTML',path.stat().st_size,'байт')


if __name__=='__main__':
    build()
