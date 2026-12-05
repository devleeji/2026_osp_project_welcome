"""
시연 전 상품 데이터 정리 스크립트 (Firebase item 노드).

사용법 (레포 최상위, venv 켠 상태):
    python tools/clean_items.py          # 1) 미리보기: 백업 + 바뀔 내용만 출력, DB는 그대로
    python tools/clean_items.py --apply  # 2) 실제 적용 (적용 직전에도 백업을 한 번 더 저장)

하는 일
  1. 전체 DB를 backup/ 폴더에 JSON으로 저장 (backup/은 .gitignore로 업로드 안 됨)
  2. 오타 상품명 수정            (RENAME)
  3. 카테고리 수정               (CATEGORY)
  4. 사진 수정                   (IMAGE)
  5. 테스트 판매자명 정리        (SELLER, 실제 회원 계정이면 건너뜀)
  6. 같은 이름 상품 중복 제거    - 리뷰/좋아요가 가장 많은 1개만 남기고,
                                   지우는 상품의 리뷰와 좋아요는 남기는 상품으로 옮김
  7. 상품이 0개인 카테고리에 시연용 상품 추가 (NEW_ITEMS)

pyrebase 주의: child() 경로는 변수에 담지 않고 매번 새로 만든다.
"""
import json
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database import DBhandler  # noqa: E402

RENAME = {"떡볶": "떡볶이", "떡": "떡볶이", "자몽 에이드": "자몽에이드"}
CATEGORY = {"김밥": "분식", "주먹밥": "분식"}
IMAGE = {"떡볶이": "static/illustrations/01_tteokbokki.png"}
SELLER = {"qwer": "테스트부스10", "opensw": "테스트부스11"}

# (상품명, 판매자, 가격, 장소, 카테고리, 이미지)
NEW_ITEMS = [
    ("자몽에이드", "테스트부스12", "3500", "정문",     "탄산음료", "10_grapefruit_ade.png"),
    ("레몬에이드", "테스트부스12", "3500", "정문",     "탄산음료", "11_lemon_ade.png"),
    ("밀크티",     "테스트부스13", "4000", "포스코관", "밀크티",   "12_milktea_1cup.png"),
    ("밀크티 2잔 세트", "테스트부스13", "7000", "포스코관", "밀크티", "13_milktea_2cups.png"),
    ("모둠튀김",   "테스트부스14", "4000", "학생문화관", "튀김",   "18_twigim.png"),
]
CATEGORIES = ["분식", "튀김", "탄산음료", "국수", "꼬치", "밀크티", "기타"]


def backup(db, tag):
    os.makedirs("backup", exist_ok=True)
    path = f"backup/firebase_{tag}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(db.get().val(), f, ensure_ascii=False, indent=2)
    print(f"백업 저장: {path}")


def main():
    apply = "--apply" in sys.argv
    DB = DBhandler()
    db = DB.db

    backup(db, "before_apply" if apply else "preview")

    items = db.child("item").get().val() or {}
    reviews = db.child("review").get().val() or {}
    likes = db.child("like").get().val() or {}
    users = db.child("user").get().val() or {}
    user_ids = {str(u.get("id")) for u in users.values() if isinstance(u, dict)}

    print(f"\n현재 상품 {len(items)}개")
    for iid, it in sorted(items.items()):
        print(f"  {iid}  {it.get('product_name')!s:<12} 판매자={it.get('seller_id')!s:<10} "
              f"카테고리={it.get('category')!s:<6} 사진={it.get('img_path')}")

    changes = []  # (설명, 함수)

    # 2~5. 필드 수정 (이름 → 카테고리/사진은 바뀐 이름 기준)
    fixed = {}
    for iid, it in items.items():
        upd = {}
        name = it.get("product_name", "")
        if name in RENAME:
            upd["product_name"] = RENAME[name]
            name = RENAME[name]
        if name in CATEGORY and it.get("category") != CATEGORY[name]:
            upd["category"] = CATEGORY[name]
        if name in IMAGE and it.get("img_path") != IMAGE[name]:
            upd["img_path"] = IMAGE[name]
        seller = str(it.get("seller_id", "")).lstrip("@")
        if seller in SELLER:
            if seller in user_ids:
                # 실제 회원 계정이면 그대로 둠 (바꾸면 그 계정 마이페이지의 '내가 등록한 상품'이 비게 됨)
                print(f"  ※ {seller} 는 실제 회원 계정이라 판매자명을 바꾸지 않습니다: {iid} {name}")
            else:
                upd["seller_id"] = SELLER[seller]
        if upd:
            changes.append((f"수정 {iid} {it.get('product_name')}: {upd}",
                            lambda i=iid, u=upd: db.child("item").child(i).update(u)))
        fixed[iid] = {**it, **upd}

    # 6. 중복 제거
    def score(iid):
        n_rev = sum(1 for r in reviews.values() if isinstance(r, dict) and r.get("item_id") == iid)
        n_like = len(likes.get(iid) or {})
        return (n_rev, n_like)

    groups = {}
    for iid, it in fixed.items():
        groups.setdefault(it.get("product_name"), []).append(iid)
    dropped = set()
    for name, ids in groups.items():
        if len(ids) < 2:
            continue
        ids.sort(key=lambda i: (-score(i)[0], -score(i)[1], i))
        keep, drops = ids[0], ids[1:]
        for d in drops:
            dropped.add(d)
            moved = [rid for rid, r in reviews.items() if isinstance(r, dict) and r.get("item_id") == d]
            users = list((likes.get(d) or {}).keys())

            def run(d=d, keep=keep, moved=moved, users=users, name=name):
                for rid in moved:
                    db.child("review").child(rid).update({"item_id": keep, "product_name": name})
                for u in users:
                    db.child("like").child(keep).child(u).set(True)
                if users:
                    db.child("like").child(d).remove()
                db.child("item").child(d).remove()
            changes.append((f"중복 삭제 {d} {name} (남김: {keep}, 리뷰 {len(moved)}개·좋아요 {len(users)}개 이동)", run))

    # 7. 시연용 상품 추가 (같은 이름이 없을 때만)
    remaining = {i: it for i, it in fixed.items() if i not in dropped}
    names = {it.get("product_name") for it in remaining.values()}
    after = {c: 0 for c in CATEGORIES}
    for it in remaining.values():
        after[it.get("category")] = after.get(it.get("category"), 0) + 1
    for name, seller, price, place, cat, img in NEW_ITEMS:
        if name in names:
            continue
        data = {"seller_id": seller, "price": price, "address": place, "status": "당일 수령 가능",
                "email": "booth@ewha.ac.kr", "category": cat,
                "description": f"{place} 부스의 {name}입니다."}
        changes.append((f"추가 {name} ({cat})",
                        lambda n=name, dt=data, im=img: DB.insert_item(n, dt, "static/illustrations/" + im)))
        after[cat] = after.get(cat, 0) + 1

    print(f"\n바뀔 내용 {len(changes)}건")
    for desc, _ in changes:
        print("  -", desc)
    print("\n정리 후 카테고리별 상품 수:", after)

    if not apply:
        print("\n미리보기만 했습니다. 내용이 맞으면 --apply 를 붙여 다시 실행하세요.")
        return
    for desc, fn in changes:
        fn()
        print("  완료:", desc)
    print(f"\n적용 끝: 상품 {len(db.child('item').get().val() or {})}개")


if __name__ == "__main__":
    main()
