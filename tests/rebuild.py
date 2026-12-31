import re, sys
def rebuild(html, out, exports):
    src=open(html).read()
    blocks=re.findall(r'<script[^>]*>([\s\S]*?)</script>', src)
    js=max(blocks, key=len)
    js=re.sub(r'\(function init\(\)\s*\{[\s\S]*?\}\)\(\);', '', js)
    js=re.sub(r'^\s*compute\(\);\s*$', '', js, flags=re.M)
    missing=[]
    for n in exports:
        if not (re.search(r'(var|let|const|function)\s+'+re.escape(n)+r'\b', js)
                or re.search(r',\s*'+re.escape(n)+r'\s*=', js)):
            missing.append(n)
    if missing:
        print(f'  {out}: MISSING declarations for {missing} — not written'); return False
    js+= '\n\nmodule.exports={'+','.join(exports)+'};\n'
    open(out,'w').write(js)
    print(f'  {out}: {len(js)} bytes, {len(exports)} exports')
    return True
CFB=['WP_A','WP_B','WP_SD','MARGIN_SD','ML_BAND','LINE_DECAY_G','lineWeight','VAR_FLOOR',
     'sigmaRem','Phi','vigFree','POSS','POSS_BY_FIELD','possValue','liveK','LIVE_K_CLOSE',
     'LIVE_K_T','KEY_SPIKE_CFB','MARGIN_BUCKETS_CFB','marginBucketsCFB',
     'LATE_BASE_CFB_REFERENCE_ONLY',
     'DATA_MODE','DATA_CH','DATA_HFA','DATA_B','DATA_PA','DATA_PB','DATA_WEEK','DATA_R',
     'DATA_ASOF','DATA_PARTIAL','DATA_LASTFULL','DATA_NG',
     'DATA_STALE_REFUSE_DAYS','dataStaleDays','dataRefusalReason','DATA_PS',
     'DATA_ACC','dataRate','dataMargin','dataWP','pregameInstrument']
NFL=['WP_A','WP_B','WP_SD','MARGIN_SD','ML_BAND','LINE_DECAY_G','lineWeight','LIVE_K',
     'LIVE_K0','LIVE_K1','liveKf','POSS_NFL','possValueNFL','liveWP','liveWP_best',
     'lateBaseNFL','spreadToWPz','spreadToWP','devigML','marginBuckets','KEY_SPIKE',
     'LATE_BASE_NFL','MARGIN_BUCKETS_NFL','pickInstrument',
     'DATA_MODE','DATA_CH','DATA_HFA','DATA_B','DATA_PA','DATA_PB','DATA_WEEK','DATA_R',
     'DATA_ASOF','DATA_PARTIAL','DATA_LASTFULL','DATA_NG',
     'DATA_STALE_REFUSE_DAYS','dataStaleDays','dataRefusalReason',
     'DATA_ACC','dataRate','dataMargin','dataWP','pregameInstrument']
ok =rebuild('/mnt/user-data/outputs/cfb2026_engine.html','/home/claude/mc.js',CFB)
ok&=rebuild('/mnt/user-data/outputs/nfl2026_season_engine.html','/home/claude/mn.js',NFL)
sys.exit(0 if ok else 1)
