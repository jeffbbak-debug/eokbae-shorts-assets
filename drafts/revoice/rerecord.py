import os, json, base64, pathlib, urllib.request, urllib.error, wave, time, subprocess, re
key = os.environ['GEMINI_API_KEY']
assert key
url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.1-flash-tts-preview:generateContent"
def git(*args): subprocess.run(["git",*args],check=True)
git("config","user.name","github-actions[bot]")
git("config","user.email","41898282+github-actions[bot]@users.noreply.github.com")
scripts=json.load(open('scripts.json'))
prompt="""친한 친구에게 방금 발견한 신기한 물건을 보여주면서 이야기하듯 말해주세요. 평소 대화하는 자연스러운 한국어 말투로, 밝지만 과하게 들뜨지 않게 말해주세요. 대본을 읽는 느낌을 피하고, 눈앞의 물건을 같이 보면서 설명하는 느낌으로 자연스럽게 이어가세요. 문장마다 힘을 주거나 끝음을 과장하지 마세요. 목소리는 가깝고 선명하게, 공간 울림 없이 유지해주세요. 편안한 중음역 여성의 목소리로 처음부터 마지막 프로필 안내까지 같은 음색과 속도로 가볍고 경쾌하게 초당 다섯 음절 정도로 읽어주세요. 문장 사이에 길게 쉬지 말고, 아래 대사만 한 호흡으로 말해주세요.

"""
prompt += """각 문단은 독립된 짧은 영상 대사입니다. 한 문단은 20초 정도로, 각 문단 사이는 2초간 확실히 조용히 쉬어주세요. 문단 안에서는 문장 사이를 짧게 연결하고, 속삭이거나 숨 섞인 소리를 내지 마세요. 듣기 편한 중간 높이의 또렷한 말소리를 유지하세요. 모든 문단을 처음부터 끝까지 빠짐없이 읽어주세요. 지시문은 읽지 마세요.
대사:

"""
groups=[[1283,1280,1281,1282],[1279,1284,1285,1286],[1289,1294,1296,1278],[1299,1290,1291,1292],[1293,1288,1287,1298],[1297,1295,1300],[1280,1283,1282,1281],[1284,1279,1286,1285],[1294,1289,1278,1296]]
for ix,group in enumerate(groups):
        n='set'+str(ix+1)
        take='B'
        item={'speech':'\n\n'.join(next(s['speech'] for s in scripts if s['id']==i) for i in group)}
        p=pathlib.Path(f"audio/{n}-{take}.wav")
        if p.exists(): continue
        p.parent.mkdir(exist_ok=True)
        print('Recording',n,take,flush=True)
        body={"contents":[{"parts":[{"text":prompt+item['speech']}]}],"generationConfig":{"responseModalities":["AUDIO"],"speechConfig":{"voiceConfig":{"prebuiltVoiceConfig":{"voiceName":"Aoede"}}}}}
        req=urllib.request.Request(url,data=json.dumps(body).encode(),headers={"x-goog-api-key":key,"Content-Type":"application/json"})
        data=None
        for attempt in range(3):
            try:
                with urllib.request.urlopen(req,timeout=120) as res:
                    data=json.load(res)["candidates"][0]["content"]["parts"][0]["inlineData"]
                break
            except urllib.error.HTTPError as e:
                info=e.read().decode()
                print("HTTP",e.code,flush=True)
                if e.code==429 and ("PerDay" in info or "per day" in info): raise SystemExit("Daily quota reached")
                if e.code not in (429,500,502,503,504): raise SystemExit("TTS unavailable")
                time.sleep(62 if e.code==429 else 8)
            except (KeyError,TimeoutError,urllib.error.URLError): time.sleep(5)
        if not data: continue
        pcm=base64.b64decode(data["data"])
        if len(pcm)<200000: continue
        if pcm.startswith(b'RIFF'): p.write_bytes(pcm)
        else:
            rate=re.search(r"rate=(\d+)",data.get("mimeType",""))
            with wave.open(str(p),"wb") as f:
                f.setparams((1,2,int(rate[1]) if rate else 24000,0,"NONE","not compressed"))
                f.writeframes(pcm)
        buf=p.read_bytes()
        print(n,take,len(buf),flush=True)
        git("add","-f","audio/")
        git("commit","-m",f"Record {n} full Aoede take {take}")
        git("push","origin","HEAD:work/voice-review-1278-1300")
        time.sleep(3)
