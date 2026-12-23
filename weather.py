"""Windows location, foreground weather app, and separate inline forecast."""
import json
import math
import os
import subprocess
import webbrowser
from urllib.parse import urlencode
from urllib.request import Request,urlopen


def api(url, **params):
    req=Request(url+'?'+urlencode(params),headers={'User-Agent':'MemoryHubDesktop/0.10'})
    with urlopen(req,timeout=9) as resp:
        return json.loads(resp.read(262144))


def location():
    if os.name!='nt':
        raise ValueError('這部電腦請使用城市查詢。')
    script="""
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Device
$watch=New-Object System.Device.Location.GeoCoordinateWatcher
try {
    if (-not $watch.TryStart($false,[TimeSpan]::FromSeconds(7))) { exit 2 }
    $end=(Get-Date).AddSeconds(4)
    while ($watch.Position.Location.IsUnknown -and (Get-Date) -lt $end) { Start-Sleep -Milliseconds 200 }
    $p=$watch.Position.Location
    if ($p.IsUnknown) { exit 2 }
    ConvertTo-Json -Compress @($p.Latitude,$p.Longitude)
} finally { $watch.Stop(); $watch.Dispose() }
"""
    r=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',script],
        capture_output=True,timeout=15,creationflags=subprocess.CREATE_NO_WINDOW)
    if r.returncode:
        raise ValueError('定位未取得。請開啟 Windows 設定 → 隱私權與安全性 → 位置，或改用城市查詢。')
    lat,lon=json.loads(r.stdout)
    return float(lat),float(lon)


def cities(name):
    rows=api('https://geocoding-api.open-meteo.com/v1/search',name=name,count=5,language='zh').get('results',[])
    return [(float(r['latitude']),float(r['longitude']),' · '.join(dict.fromkeys(v for v in
        (r.get('name'),r.get('admin1'),r.get('country')) if v))) for r in rows]


def forecast(lat,lon,label):
    if not (-90<=lat<=90 and -180<=lon<=180):
        raise ValueError('地點座標無效。')
    data=api('https://api.open-meteo.com/v1/forecast',latitude=round(lat,2),longitude=round(lon,2),
             current='temperature_2m,weather_code',timezone='auto',forecast_days=1)['current']
    temp=float(data['temperature_2m'])
    if not math.isfinite(temp): raise ValueError('目前沒有可用的溫度。')
    c=int(data['weather_code'])
    if c==0: desc='晴朗'
    elif c in (1,2,3): desc=['晴時多雲','局部多雲','陰天'][c-1]
    elif c in (45,48): desc='霧'
    elif 51<=c<=57: desc='細雨'
    elif 61<=c<=67 or 80<=c<=82: desc='降雨'
    elif 71<=c<=77 or c in (85,86): desc='降雪'
    elif c>=95: desc='雷雨'
    else: desc='天氣狀況未提供'
    return dict(summary=f'{temp:.0f}°C · {desc}',place=label,time=data['time'])


def open_native():
    if os.name=='nt':
        # Discover the installed app's AUMID rather than assume its entry point.
        script="""$id=Get-StartApps | Where-Object { $_.AppID -like 'Microsoft.BingWeather_*!*' } | Select-Object -First 1 -ExpandProperty AppID
if ($id) { Start-Process explorer.exe -ArgumentList ("shell:AppsFolder\\"+$id); exit 0 }; exit 1"""
        try:
            r=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',script],
                capture_output=True,timeout=6,creationflags=subprocess.CREATE_NO_WINDOW)
            if r.returncode==0:return '已開啟 Windows 天氣。'
        except (OSError,subprocess.TimeoutExpired):
            pass
    if not webbrowser.open('https://www.msn.com/zh-tw/weather'):
        raise ValueError('請在瀏覽器開啟 www.msn.com/zh-tw/weather。')
    return '已開啟 MSN 天氣網頁，可在頁面允許定位。'
