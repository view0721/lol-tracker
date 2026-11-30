"""내 롤 전적을 Riot API로 가져와 data/matches.json 에 쌓는 스크립트.
표준 라이브러리만 사용하므로 pip 설치가 필요 없습니다."""
import json, os, sys, time, datetime
import urllib.request, urllib.parse, urllib.error

KEY = os.environ.get("RIOT_API_KEY", "").strip()
GAME_NAME = "알아서할게"
TAG_LINE = "0721"
HOST = "https://asia.api.riotgames.com"  # 한국 서버는 asia 라우팅
OUT = "data/matches.json"
FETCH_COUNT = 20      # 한 번에 확인할 최근 경기 수
MAX_KEEP = 300        # 파일에 보관할 최대 경기 수
QUEUES = {400, 420, 430, 440, 490}  # 일반/솔로랭크/자유랭크만 (칼바람 등 제외)


def get(path):
    req = urllib.request.Request(HOST + path, headers={"X-Riot-Token": KEY})
    for _ in range(4):
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 429:  # 호출 제한: 잠시 기다렸다 재시도
                time.sleep(int(e.headers.get("Retry-After", "5")) + 1)
                continue
            if e.code in (401, 403):
                sys.exit("API 키가 만료됐거나 올바르지 않아요. 개발자 포털에서 키를 새로 발급받고 "
                         "GitHub Secrets의 RIOT_API_KEY를 갱신하세요.")
            raise
    sys.exit("호출 제한 때문에 요청에 실패했어요. 잠시 후 다시 실행하세요.")


def summarize(match, puuid):
    info = match["info"]
    me = next(p for p in info["participants"] if p["puuid"] == puuid)
    team_kills = sum(p["kills"] for p in info["participants"] if p["teamId"] == me["teamId"])
    minutes = info["gameDuration"] / 60
    cs = me["totalMinionsKilled"] + me["neutralMinionsKilled"]
    return {
        "id": match["metadata"]["matchId"],
        "start": info["gameStartTimestamp"],
        "queue": info["queueId"],
        "minutes": round(minutes, 1),
        "champ": me["championName"],
        "pos": me.get("teamPosition", ""),
        "win": me["win"],
        "k": me["kills"], "d": me["deaths"], "a": me["assists"],
        "kp": round((me["kills"] + me["assists"]) / team_kills * 100) if team_kills else 0,
        "cs": cs,
        "csm": round(cs / minutes, 1) if minutes else 0,
        "vision": me["visionScore"],
        "dmg": me["totalDamageDealtToChampions"],
        "taken": me["totalDamageTaken"],
    }


def main():
    if not KEY:
        sys.exit("RIOT_API_KEY 환경변수가 없어요.")
    q = urllib.parse.quote
    acc = get(f"/riot/account/v1/accounts/by-riot-id/{q(GAME_NAME)}/{q(TAG_LINE)}")
    puuid = acc["puuid"]

    try:
        with open(OUT, encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        data = {"matches": []}
    known = {m["id"] for m in data["matches"]}

    ids = get(f"/lol/match/v5/matches/by-puuid/{puuid}/ids?start=0&count={FETCH_COUNT}")
    added = 0
    for mid in ids:
        if mid in known:
            continue
        m = get(f"/lol/match/v5/matches/{mid}")
        if m["info"]["queueId"] in QUEUES:
            data["matches"].append(summarize(m, puuid))
            added += 1
        time.sleep(0.2)

    data["matches"].sort(key=lambda x: x["start"], reverse=True)
    data["matches"] = data["matches"][:MAX_KEEP]
    data["player"] = f"{GAME_NAME}#{TAG_LINE}"
    data["updated"] = datetime.datetime.now(datetime.timezone.utc).isoformat()

    os.makedirs("data", exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print(f"새 경기 {added}개 추가, 총 {len(data['matches'])}개 보관")


if __name__ == "__main__":
    main()
