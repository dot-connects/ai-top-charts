"""All reader-facing copy, Korean and English side by side."""
from __future__ import annotations

UNIT: dict[str, dict[str, tuple[str, str]]] = {
    "ko": {
        "cumulative_visitors": ("누적 방문자", "명"), "cumulative_users": ("누적 이용자", "명"), "members": ("회원", "명"),
        "daily_peak": ("하루 최고", "명"), "monthly_active": ("한 달 이용자", "명"), "downloads": ("다운로드", "회"),
        "play_installs_floor": ("플레이스토어 설치", "회"), "copies_sold": ("판매", "장"), "plays": ("플레이", "회"), "pageviews": ("조회", "회"), "visits": ("누적 방문", "회"),
        "ios_ratings": ("앱스토어 평가", "개"), "revenue_krw": ("매출", ""), "revenue_usd": ("매출", ""), "hn_points": ("해커뉴스 추천", "점"),
    },
    "en": {
        "cumulative_visitors": ("visitors in total", ""), "cumulative_users": ("users in total", ""), "members": ("members", ""),
        "daily_peak": ("on the best day", ""), "monthly_active": ("in a month", ""), "downloads": ("downloads", ""),
        "play_installs_floor": ("Google Play installs", ""), "copies_sold": ("copies sold", ""), "plays": ("plays", ""), "pageviews": ("page views", ""), "visits": ("visits", ""),
        "ios_ratings": ("App Store ratings", ""), "revenue_krw": ("revenue", ""), "revenue_usd": ("revenue", ""), "hn_points": ("Hacker News points", ""),
    },
}

T: dict[str, dict] = {
    "ko": {
        "brand": "왔다감", "switch": "English", "skip": "본문으로 바로 가기",
        "nav": {"home": "규모", "boards": "순위", "new": "연표", "how": "기준"},
        "title": "왔다감 | AI로 만든 서비스, 몇 명이나 왔다 갔을까",
        "desc": "AI로 만든 사이트·앱·게임을 실제 이용 규모로 정리했습니다. 모든 숫자에 출처와 기준 시점이 있습니다.",
        "h1": "AI로 만든 서비스, 몇\u00a0명이나 왔다\u00a0갔을까?",
        "lead": "{n}곳의 공개된 기록 {f}건을 모았어요. 숫자마다 출처와 시점이 붙어 있어요.",
        "region": {"": "한국·글로벌", "kr": "한국", "world": "글로벌"},
        "kind": {"": "전체", "web": "사이트", "app": "앱", "game": "게임"},
        "tier": {1_000_000: "100만 이상", 100_000: "10만 이상", 10_000: "1만 이상", 1_000: "1천 이상", 0: "1천 미만"},
        "waiting": "숫자를 기다리는 곳", "waitingnote": "공개된 이용 수치가 아직 없어요", "nofigure": "공개 수치 없음",
        "trust": {"store": "직접 확인", "press": "언론 보도", "maker": "제작자 발표", "retold": "재인용"},
        "old": "6개월 지난 기록",
        "board": {"visits": "방문자", "users": "이용자", "peak": "하루 최고", "downloads": "다운로드", "sales": "판매", "plays": "플레이", "revenue": "매출(원)", "revenue-usd": "매출(달러)"},
        "boardh1": {"visits": "누적 방문자 순위", "users": "누적 이용자 순위", "peak": "하루 최고 이용자 순위", "downloads": "다운로드 순위", "sales": "판매량 순위", "plays": "플레이 횟수 순위", "revenue": "공개된 매출 순위", "revenue-usd": "공개된 매출 순위 (달러)"},
        "boardnote": {
            "visits": "문을 연 뒤 다녀간 사람을 모두 더한 숫자예요. 시점이 서로 다르니 함께 봐 주세요.",
            "users": "가입했거나 실제로 써 본 사람 수예요.",
            "peak": "가장 붐빈 하루에 몇 명이 왔는지 비교했어요.",
            "downloads": "앱을 받은 횟수예요. '+'가 붙은 값은 플레이스토어가 알려 주는 최소 설치 수예요.",
            "sales": "돈을 내고 산 사람만 셌어요.",
            "plays": "한 사람이 여러 번 해도 모두 세는 숫자예요.",
            "revenue": "금액이 공개된 곳만 있어요. 기간이 서로 달라요. 수수료와 비용을 빼기 전 금액일 수 있어요.",
            "revenue-usd": "금액이 공개된 곳만 있어요. 총액과 기간별 금액이 섞여 있으니 각 기록의 출처를 확인해 주세요.",
        },
        "kindh1": {"web": "AI로 만든 사이트 모음", "app": "AI로 만든 앱 모음", "game": "AI로 만든 게임 모음"},
        "kindnote": "{n}곳을 이용 규모가 큰 순서로 정리했어요. 숫자의 종류가 달라서 등수는 매기지 않았어요.",
        "f": {"kind": "종류", "maker": "만든 사람", "ai": "AI 제작", "time": "만든 시간", "open": "문 연 때", "spread": "퍼진 계기", "place": "순위"},
        "ai": {"full": "AI로 거의 전부 제작", "assisted": "AI와 함께 제작"},
        "placed": "{board} {n}위", "visit": "들어가 보기", "down": "{day}에 접속되지 않았어요.",
        "norecord": "공개된 이용 수치가 아직 없어요. 만든 분이라면 알려 주세요.",
        "log": "이용 기록", "cite": "이 기록 인용하기", "citetext": "{name}, {label} {value} ({month} 기준, {source}). 정리: 왔다감 {url}",
        "copy": "복사하기", "badge": "내 사이트에 붙이기", "badgenote": "만든 분이라면 아래 코드를 붙여 넣으세요. 기록이 바뀌면 뱃지도 바뀌어요.",
        "near": "비슷한 곳", "wrong": "숫자가 다른가요?", "wrongnote": "새 숫자를 확인할 수 있는 링크를 보내 주시면 고칠게요. 만든 분이 원하면 페이지를 내려요.",
        "fix": "수정·삭제 요청", "rectitle": "{name} 이용 기록, {label} {value}",
        "newh1": "언제 무엇이 떴나", "newnote": "공개된 숫자를 시간 순서로 다시 놓았어요. 어떤 서비스가 언제 붐볐는지 보여요.",
        "howh1": "숫자를 싣는 기준", "howdesc": "왔다감이 이용 수치를 고르고 순서를 정하는 방법",
        "how": """<h2>우리가 잰 숫자가 아니에요</h2><p>언론, 만든 사람, 앱 장터가 공개한 숫자를 모아 출처와 함께 적어요. 추정하거나 계산해서 만든 숫자는 싣지 않아요.</p>
<h2>도장은 누가 확인해 준 숫자인지 알려 줘요</h2><ul><li>직접 확인: 앱 장터나 공개된 화면에 적힌 값을 우리가 봤어요.</li><li>언론 보도: 기사에 실렸어요. 만든 사람이 기자에게 말한 값인 경우가 많아요.</li><li>제작자 발표: 만든 사람이나 제작 도구 회사가 직접 밝혔어요.</li><li>재인용: 다른 글이 옮긴 값이에요. 처음 출처를 찾지 못해 순위에는 넣지 않아요.</li></ul>
<h2>서로 다른 숫자를 바꿔 계산하지 않아요</h2><p>방문자 100명과 판매 100장은 무게가 달라요. 그래서 첫 화면에서는 규모만 묶고, 1위와 2위는 같은 종류의 숫자끼리만 매겨요.</p><p>하루에 28만 명이 왔다면 전체 방문도 28만 명 이상이에요. 이런 방식으로 확실한 최소 규모만 써요. 같은 달의 숫자가 출처마다 다르면 둘 다 적고 작은 쪽을 기준으로 삼아요. 조회 수, 평가 수, 매출은 규모를 정할 때 쓰지 않아요.</p>
<h2>싣는 곳</h2><p>개인이나 작은 팀이 만들었고, AI로 만들었다는 근거를 링크로 확인할 수 있어야 해요. 도박, 성인물, 특정인을 쫓는 서비스는 싣지 않아요. 문을 닫은 곳도 기록은 남겨 둬요.</p>
<h2>광고와 순서</h2><p>돈을 받고 순서를 바꾸지 않아요.</p>
<h2 id="fix">수정, 삭제, 추가 요청</h2><p>근거 링크가 있으면 고쳐요. 만든 분이 삭제를 원하면 이유를 묻지 않고 내려요. 지금은 GitHub 계정이 필요해요.</p><p class="actions"><a class="button" href="{issue}">수정·삭제 요청</a><a class="button quiet" href="{add}">새 서비스 알리기</a></p>""",
        "foot": "공개된 숫자를 옮긴 기록이며 실제 이용 규모 전체를 뜻하지 않습니다. 왔다감은 여기 실린 서비스들과 관계가 없습니다.",
        "ogline": "AI로 만든 서비스, 몇 명이나 왔다 갔을까?",
    },
    "en": {
        "brand": "Were Here", "switch": "한국어", "skip": "Skip to content",
        "nav": {"home": "By size", "boards": "Rankings", "new": "Timeline", "how": "Method"},
        "title": "Were Here | How many people used it? AI-built apps, on the record",
        "desc": "Sites, apps and games built with AI, sorted by how many people actually used them. Every number has a source and a date.",
        "h1": "Built with AI. How many people actually showed up?",
        "lead": "{f} published figures for {n} sites, apps and games. Each one shows where it came from and when.",
        "region": {"": "Everywhere", "kr": "Korea", "world": "Rest of the world"},
        "kind": {"": "All", "web": "Sites", "app": "Apps", "game": "Games"},
        "tier": {1_000_000: "Over a million", 100_000: "Over 100,000", 10_000: "Over 10,000", 1_000: "Over 1,000", 0: "Under 1,000"},
        "waiting": "Waiting for a number", "waitingnote": "No usage figure published yet", "nofigure": "No public figure",
        "trust": {"store": "We checked", "press": "Press", "maker": "Maker says", "retold": "Second-hand"},
        "old": "over 6 months old",
        "board": {"visits": "Visitors", "users": "Users", "peak": "Best day", "downloads": "Downloads", "sales": "Copies sold", "plays": "Plays", "revenue": "Revenue (₩)", "revenue-usd": "Revenue ($)"},
        "boardh1": {"visits": "Most visited AI-built sites", "users": "AI-built products with the most users", "peak": "Busiest single day", "downloads": "Most downloaded AI-built apps", "sales": "Best-selling AI-built games and apps", "plays": "Most played", "revenue": "Published revenue, in won", "revenue-usd": "Published revenue of AI-built products"},
        "boardnote": {
            "visits": "Everyone who came since launch. The dates differ, so read them together.",
            "users": "People who signed up or used the product.",
            "peak": "How many people came on the busiest day.",
            "downloads": "Times the app was downloaded. A plus sign marks the minimum shown by Google Play.",
            "sales": "Only people who paid.",
            "plays": "Every play counts, even repeat plays by one person.",
            "revenue": "Only products that published an amount. Periods differ, and fees may not be deducted.",
            "revenue-usd": "Only products that published an amount. Totals and shorter periods are mixed, so check each source.",
        },
        "kindh1": {"web": "Websites built with AI", "app": "Apps built with AI", "game": "Games built with AI"},
        "kindnote": "{n} entries, largest first. The figures measure different things, so there are no places here.",
        "f": {"kind": "Type", "maker": "Made by", "ai": "AI's part", "time": "Time to build", "open": "Opened", "spread": "How it spread", "place": "Ranking"},
        "ai": {"full": "Almost entirely written by AI", "assisted": "Built with AI help"},
        "placed": "No. {n} for {board}", "visit": "Try it", "down": "The site did not respond on {day}.",
        "norecord": "No usage figure has been published yet. If you made this, tell us.",
        "log": "The record", "cite": "Quote this record", "citetext": "{name}: {value} {label} ({month}, {source}). Via Were Here {url}",
        "copy": "Copy", "badge": "Put it on your site", "badgenote": "Made this? Paste the code below. The badge changes when the record does.",
        "near": "Similar", "wrong": "Is a number wrong?", "wrongnote": "Send a link that shows the new figure and we will correct it. Makers can have their page removed.",
        "fix": "Correct or remove", "rectitle": "{name}: {value} {label}",
        "newh1": "What took off, and when", "newnote": "The same published figures in the order they happened, so you can see when each one was busy.",
        "howh1": "How numbers get in", "howdesc": "How Were Here chooses usage figures and decides the order",
        "how": """<h2>We did not measure these</h2><p>We collect figures published by the press, by makers and by app stores, and show the source for each. We never estimate a number.</p>
<h2>The stamp says who vouches for it</h2><ul><li>We checked: we saw the value on an app store or another public page.</li><li>Press: a news outlet reported it, often quoting the maker.</li><li>Maker says: the maker, or the AI tool company, published it.</li><li>Second-hand: another article repeated it and we could not find the original. These never enter a ranking.</li></ul>
<h2>We do not convert one kind of number into another</h2><p>A hundred visits and a hundred sales are not the same thing. The front page groups entries by size only. Places are given only among figures of the same kind.</p><p>If 280,000 people came in one day, the total is at least 280,000. We use only that kind of certain minimum. When two sources disagree about the same month, we show both and use the smaller. Page views, ratings and revenue never decide the size.</p>
<h2>What gets listed</h2><p>Products by individuals and small teams, with a link that shows AI built them. No gambling, no adult content, nothing that tracks a person. Closed products keep their record.</p>
<h2>Ads and order</h2><p>Nobody can pay to change the order.</p>
<h2 id="fix">Corrections, removals, additions</h2><p>Send a link and we will fix it. If you made it and want it gone, we remove it without asking why. For now this needs a GitHub account.</p><p class="actions"><a class="button" href="{issue}">Correct or remove</a><a class="button quiet" href="{add}">Suggest a product</a></p>""",
        "foot": "These are published figures, not a full measure of use. Were Here is not affiliated with the products listed.",
        "ogline": "Built with AI. How many people actually showed up?",
    },
}
