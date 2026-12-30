"""Обзорный круг Гизель для Condor 3. Проверка по готовому плану."""
import configparser
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from Caucasus3Build import read_airports, check, code, coords, h, name, out, root, tf

land = out
plans = Path(__file__).resolve().parents[1]/'FlightPlans'
plan = plans/'Caucasus3Summer Gizel.fpl'


def ground(x, y):
    i,j = round(x/30),round(y/30)
    return int(h(i//192,j//192)[i%192,j%192])


def route():
    check(land.samefile(out), 'Не подключена Caucasus3Summer')
    airports = read_airports((land/(name+'.apt')).read_bytes())
    air = next(a for a in airports if a['name']=='Gizel')
    points = {}
    with (land/(name+'.cup')).open(encoding='ascii') as f:
        for row in list(csv.reader(f))[1:]:
            points[row[0]] = (int(row[3][:2])+float(row[3][2:-1])/60,
                              int(row[4][:3])+float(row[4][3:-1])/60)
    start = ('Gizel',air['lat'],air['lon'])
    track = [start, ('Gizel village',*points['Gizel']),
             ('Verkhniy Taguzbarz',42.992755,44.542506),
             ('Pastbishchny',42.95053763,44.48852438),
             ('Sakinbarz',42.94476,44.52710), ('Fetkhuz',*points['Fetuz']),
             ('Lysaya',*points['Lusaya 1035']),start]
    result = []
    for label,lat,lon in track:
        x,y = coords(dict(lat=lat,lon=lon))
        check(0<x<737280 and 0<y<345600,label)
        z = ground(x,y)
        check(label!='Gizel' or z==air['elev'],label)
        result.append((label,round(x,3),round(y,3),z,lat,lon))
    nearest = min(airports,key=lambda a:math.dist(coords(a),result[1][1:3]))
    check(nearest==air,'Ближайшая площадка')
    return result


def make(points):
    cfg = configparser.ConfigParser(interpolation=None)
    cfg.optionxform = str
    cfg['Version'] = {'Condor version':'3000'}
    cfg['Task'] = {'Landscape':name,'Count':str(len(points))}
    task = cfg['Task']
    for i,(label,x,y,z,lat,lon) in enumerate(points):
        angle = 90 if i==0 else 180 if i in (1,len(points)-1) else 360
        fields = dict(Name=label,PosX=x,PosY=y,PosZ=z,Airport=int(i==0),
                      SectorType=0,SectorDirection=0,Radius=800 if i in (0,1,len(points)-1) else 600,
                      Angle=angle,Altitude=1500,Width=0,Height=4000 if i==1 else 10000,Azimuth=0)
        for k,v in fields.items():
            task[f'TP{k}{i}']=str(v)
    task.update(PZCount='0',DisabledAirspaces='')
    # Только параметры симуляции из ранее собранного локального плана.
    base = configparser.ConfigParser(interpolation=None)
    base.optionxform = str
    base.read(plan,encoding='ascii')
    for section in ['Weather','WeatherZone0','Plane','GameOptions']:
        cfg[section] = dict(base[section])
        for k,v in cfg[section].items():
            if k not in ('Name','Skin','Class'):
                check(math.isfinite(float(v)),k)
    cfg['WeatherZone0'].update(Name='Base',WindDir='355',WindSpeed='4',WindUpperSpeed='5',
        ThermalsTemp='25',ThermalsDew='5',ThermalsInversionheight='3200',
        ThermalsStrength='3',ThermalsActivity='4',ThermalsFlatsActivity='3',HighCloudsCoverage='1')
    cfg['Plane'].update(Name='ASW28-15',Class='Standard',Skin='Default',Water='0')
    cfg['GameOptions'].update(StartType='2',StartHeight='1500',StartTime='13',StartTimeWindow='0',
        TurnpointHelpersRange='20',ThermalHelpersRange='5',AllowHeightRecovery='1',
        AllowExternalView='1',PenaltyHeightRecovery='0',PenaltyThermalHelpers='0')
    cfg['Description'] = {'Text':'Gizel - Pastbishchny - Fetkhuz - Lysaya - Gizel. Air start. Climb to 2800 m MSL before the ridge. Height recovery enabled. Simulation only.'}
    buf = io.StringIO()
    cfg.write(buf,space_around_delimiters=False)
    return buf.getvalue().replace('\n','\r\n').encode('ascii')


def inspect(points):
    files = json.loads((root/'SHA256.json').read_text('utf8'))
    needed = {name+'.trn', name+'.apt', name+'.cup', name+'.ini','Airports/GizelG.c3d','Airports/GizelO.c3d'}
    total = 0
    terrain = []
    for a,b in zip(points,points[1:]):
        x,y = a[1:3]
        dx,dy = b[1]-x,b[2]-y
        d = math.hypot(dx,dy)
        n = math.ceil(d/30)
        profile = []
        for j in range(n+1):
            u,v = x+dx*j/n,y+dy*j/n
            tile = code(int(u//5760),int(v//5760))
            needed.update([f'HeightMaps/h{tile}.tr3',f'ForestMaps/{tile}.for',f'Textures/t{tile}.dds'])
            model = f'Autogen/o{tile}.c3d'
            if model in files:
                needed.add(model)
            z = ground(u,v)
            profile.append(z)
            terrain.append((total+d*j/n,z))
        total+=d
        print(b[0],round(d/1000,3),round(total/1000,3),b[3],max(profile))
    for rel in sorted(needed):
        with (land/rel).open('rb') as f:
            check(hashlib.file_digest(f,'sha256').hexdigest()==files[rel],rel)
    print('Проверено файлов',len(needed),'участков',sum(p.endswith('.tr3') for p in needed))
    print('Длина и условный остаток над рельефом от 2800 м при 1:35',
          round(total,1),round(min(2800-d/35-z for d,z in terrain)))


if __name__=='__main__':
    points = route()
    data = make(points)
    inspect(points)
    check(plan.read_bytes().replace(b'\r\n',b'\n')==data.replace(b'\r\n',b'\n'),plan)
    print('План проверен',plan)
