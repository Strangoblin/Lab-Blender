"""Plot measured trunk inputs and fitted samples without importing the fitter.

Diagnostic source projections use independent horizontal scales per panel;
they are not silhouettes at a common tree scale. Only the first six measured
profiles are drawn; asset fallback entries remain in the signed library.
"""
from pathlib import Path
import hashlib
import json
import math

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[6]
DATA = ROOT / 'Data/261018-PCG-Plants'
LIBRARY = DATA / 'generated-trunk-data/prototypes-v1/library.json'
OUT = DATA / 'previews/prototype-random-v1/source-projections'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    if OUT.exists():
        raise FileExistsError(OUT)
    OUT.mkdir(parents=True)
    library_sha = sha(LIBRARY)
    data = json.loads(LIBRARY.read_text(encoding='utf-8'))
    profiles = [p for p in data['prototypes'] if p['id'].startswith(('PSYL-', 'OAK-'))]
    font_path = Path('C:/Windows/Fonts/arial.ttf')
    font = ImageFont.truetype(str(font_path), 15) if font_path.exists() else ImageFont.load_default()
    small = ImageFont.truetype(str(font_path), 12) if font_path.exists() else font
    width, row_height, header = 1260, 330, 66
    image = Image.new('RGB', (width, header + row_height * len(profiles)), '#f7f7f4')
    draw = ImageDraw.Draw(image)
    draw.text((18, 10), 'Measured trunk inputs: source support vs fitted prototype samples', font=font, fill='#202028')
    draw.text((18, 34), 'Grey: TLS points / joined QSM leader. Blue: fitted centers. Orange: 13 runtime samples. Red: inferred QSM gaps > 0.1 m.', font=small, fill='#303038')
    manifest = []
    for row, profile in enumerate(profiles):
        identity = profile['id']
        fit_path = DATA / 'reports/trunk-prototypes-v1' / (identity + '-fit.json')
        fit = json.loads(fit_path.read_text(encoding='utf-8'))
        source = DATA / profile['source']['file']
        if sha(source) != profile['source']['sha256']:
            raise ValueError('Raw source identity changed: ' + identity)
        normalization = profile['normalization']
        divisor = normalization['position_divisor_m']
        origin = normalization['origin_xyz_m']
        def norm(point):
            return [(float(point[k])-origin[k])/divisor for k in range(3)]
        measured = fit.get('measured_centers_xyz_m', fit.get('joined_leader_centers_xyz_m'))
        measured = [norm(p) for p in measured]
        fitted = [norm(p) for p in fit['smoothed_centers_xyz_m']]
        controls = [p['position'] for p in profile['samples']]
        cloud = []
        if identity.startswith('PSYL-'):
            with source.open(encoding='utf-8') as stream:
                next(stream)
                for index, line in enumerate(stream):
                    if index % 45 == 0:
                        cloud.append(norm([float(v) for v in line.split()[:3]]))
        else:
            cloud = measured
        bridges = profile['quality'].get('leader_bridges', [])
        radius = fit['smoothed_radius_m']
        base_radius = normalization['base_radius_m']
        for column in range(3):
            left, top = 24 + column*414, header + row*row_height + 48
            right, bottom = left+365, top+245
            title = ('X / observed span', 'Y / observed span', 'Radius / observed base')[column]
            draw.text((left, top-39), identity + '  |  ' + title, font=small, fill='#111820')
            if column < 2:
                horizontal = [p[column] for p in cloud+fitted+controls]
                low, high = min(horizontal), max(horizontal)
                padding = max((high-low)*.08, .0003)
                low, high = low-padding, high+padding
            else:
                low, high = 0., max(1.05, max(radius)/base_radius*1.05)
            def point(x, y):
                return (left+(x-low)/(high-low)*(right-left), bottom-y/1.04*(bottom-top))
            for i in range(5):
                x = low+(high-low)*i/4
                px = point(x, 0)[0]
                draw.line((px,top,px,bottom), fill='#deded9')
                draw.text((px-20,bottom+7), format(x,'.3g'), font=small, fill='#414149')
                z = i/4
                py = point(low,z)[1]
                draw.line((left,py,right,py), fill='#deded9')
                draw.text((left-22,py-6),str(z),font=small,fill='#414149')
            draw.rectangle((left,top,right,bottom), outline='#777780')
            if column < 2:
                for p in cloud:
                    xy=point(p[column],p[2]);draw.ellipse((xy[0]-1,xy[1]-1,xy[0]+1,xy[1]+1),fill='#bcbcc0')
                draw.line([point(p[column],p[2]) for p in measured], fill='#96969e', width=1)
                draw.line([point(p[column],p[2]) for p in fitted], fill='#165da4', width=2)
                # The bridge list's coordinates are included in the receipt;
                # separate audit text identifies inference where its schema
                # differs, without fabricating missing segment coordinates.
                for bridge in bridges:
                    if bridge.get('gap_m',0.) > .1:
                        a,b=bridge.get('start_xyz_m'),bridge.get('end_xyz_m')
                        if a is not None and b is not None:
                            a,b=norm(a),norm(b)
                            draw.line((point(a[column],a[2]),point(b[column],b[2])),fill='#b83538',width=3)
                dots=[point(p[column],p[2]) for p in controls]
            else:
                draw.line([point(r/base_radius,p[2]) for r,p in zip(radius,fitted)], fill='#165da4',width=2)
                dots=[point(s['radius'],s['position'][2]) for s in profile['samples']]
            for x,y in dots:
                draw.ellipse((x-3,y-3,x+3,y+3),fill='#e0801f')
            draw.text((left,bottom+23),'Y axis = Z / observed span; horizontal scale differs per panel',font=small,fill='#414149')
        manifest.append({'id':identity,'source_sha256':sha(source),'fit_report':str(fit_path.relative_to(ROOT)),
                         'fit_sha256':sha(fit_path),'raw_display_samples':len(cloud),
                         'qsm_bridge_count':len(bridges),'qsm_bridge_max_m':profile['quality'].get('leader_endpoint_gap_max_m')})
    path=OUT/'measured-profiles.png';image.save(path)
    result={'schema':'pcg-plants.prototype-source-projection.v1','library_sha256':library_sha,
            'reader_sha256':sha(Path(__file__)),'image':str(path.relative_to(ROOT)),'image_sha256':sha(path),
            'profiles':manifest,'visual_status':'pending actual observation',
            'scope':'Raw TLS projections and joined QSM support against independently loaded fitting audit; no fitter/runtime evaluator import. Horizontal scales differ and this is not a common-scale silhouette comparison.'}
    (OUT/'receipt.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    if sha(LIBRARY)!=library_sha:
        raise RuntimeError('Library changed during projection')
    print(path)


if __name__=='__main__':
    main()
