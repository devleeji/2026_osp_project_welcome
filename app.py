import os
import uuid
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
import hashlib
from datetime import timedelta, datetime
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.config["SECRET_KEY"] = "helloosp"
app.permanent_session_lifetime = timedelta(days=7)  # 로그인 상태 유지 기간

# 업로드된 사진을 static/images 폴더에 저장하도록 설정
UPLOAD_FOLDER = 'static/images'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
from database import DBhandler
DB = DBhandler()

def get_product_list_items(user_id=None):
    items = DB.get_items_with_likes(user_id)
    rating_totals = {}
    rating_counts = {}

    for review in (DB.get_reviews() or {}).values():
        item_id = review.get('item_id')
        if item_id not in items:
            continue
        try:
            rating = float(review.get('rating'))
        except (TypeError, ValueError):
            continue
        rating_totals[item_id] = rating_totals.get(item_id, 0) + rating
        rating_counts[item_id] = rating_counts.get(item_id, 0) + 1

    for item_id, item in items.items():
        count = rating_counts.get(item_id, 0)
        item['average_rating'] = rating_totals[item_id] / count if count else None

    return items

# 메인 페이지 (루트 라우팅)
@app.route("/")
def index():
    # main page = product list
    return render_template("list.html", items=get_product_list_items(session.get('id')))

# 로그인 페이지 - 담당: 이지원
@app.route("/login")
def login():
    return render_template("login.html")


# 회원가입 페이지 - 담당: 이지원
@app.route("/signup")
def signup():
    return render_template("signup.html")


# 회원가입 POST 처리 - 담당: 이지원
@app.route("/signup_post", methods=['POST'])
def register_user():
    data = request.form
    pw = request.form['pw']
    pw_hash = hashlib.sha256(pw.encode('utf-8')).hexdigest()

    if DB.insert_user(data, pw_hash):
        flash("회원가입이 완료됐어요. 로그인해 주세요.")  
        return redirect('/login')
    else:
        return render_template("signup.html", error="이미 사용 중인 아이디예요.")   

# 아이디 중복 확인 (AJAX) - 담당: 이지원
# 회원가입 화면의 '중복 확인' 버튼이 /check_id?id=입력값 으로 요청을 보냄
@app.route("/check_id")
def check_id():
    user_id = request.args.get('id', '').strip()
    if not user_id:
        return jsonify({"available": False, "message": "아이디를 입력해 주세요."})
    if DB.user_duplicate_check(user_id):
        return jsonify({"available": True, "message": "사용할 수 있는 아이디예요."})
    return jsonify({"available": False, "message": "이미 사용 중인 아이디예요."})


# 상품 목록 - 담당: 양설아
@app.route("/list")
def view_list():
    return render_template("list.html", items=get_product_list_items(session.get('id')))


# 리뷰 목록 - 담당: 양설아 (데이터 연동 및 페이지네이션: 이지원)
@app.route("/review")
def view_review():
    page = request.args.get('page', 1, type=int)
    per_page = 4  # 2x2 레이아웃, 한 페이지당 4개

    # 필터 및 정렬 파라미터 받기
    selected_item_id = request.args.get('item_id', '').strip()  # 추가 : 상품 ID 받기
    selected_location = request.args.get('location', '').strip()
    selected_category = request.args.get('category', '').strip()
    selected_rating = request.args.get('rating', '').strip()
    with_photo = request.args.get('with_photo', '').strip()
    sort_by = request.args.get('sort', 'latest').strip()

    all_reviews_dict = DB.get_reviews() or {}
    all_items_dict = DB.get_items() or {}

    # 최신순 / 오래된순 정렬
    all_reviews = list(all_reviews_dict.items())
    if sort_by != 'oldest':
        all_reviews = all_reviews[::-1]

    # 필터링 적용
    known_locations = ['학생문화관', '생활관', '정문', '포스코관', '대강당']
    known_categories = ['분식', '튀김', '탄산음료', '국수', '꼬치', '밀크티']

    filtered_reviews = []
    for rev_id, rev in all_reviews:
        # 추가 : 상품 상세에서 넘어온 경우 해당 상품 리뷰만 필터링
        if selected_item_id and str(rev.get('item_id', '')) != selected_item_id:
            continue

        item = all_items_dict.get(rev.get('item_id'), {}) or {}
        item_loc = str(item.get('address') or rev.get('location') or '')
        item_cat = str(item.get('category') or item.get('type') or rev.get('category') or '')

        # 1) 위치 필터
        if selected_location:
            if selected_location == '기타':
                if any(loc in item_loc for loc in known_locations):
                    continue
            elif selected_location not in item_loc:
                continue

        # 2) 유형 필터
        if selected_category:
            if selected_category == '기타':
                if any(cat in item_cat for cat in known_categories):
                    continue
            elif selected_category not in item_cat:
                continue

        # 3) 별점 필터
        if selected_rating:
            try:
                rev_rating = int(float(rev.get('rating', 0)))
                if rev_rating != int(selected_rating):
                    continue
            except (ValueError, TypeError):
                continue

        # 4) 사진 포함 필터
        if with_photo == '1':
            imgs = rev.get('img_filename')
            has_img = (isinstance(imgs, str) and imgs.strip() != '') or (
                isinstance(imgs, list) and any(str(i).strip() != '' for i in imgs)
            )
            if not has_img:
                continue

        filtered_reviews.append((rev_id, rev))

    # 필터링된 리뷰 기준으로 평균 별점 및 별점 분포 계산
    rating_counts = {5: 0, 4: 0, 3: 0, 2: 0, 1: 0}
    rating_sum = 0
    for _, rev in filtered_reviews:
        try:
            r = int(float(rev.get('rating', 0)))
        except (ValueError, TypeError):
            r = 0
        if 1 <= r <= 5:
            rating_counts[r] += 1
            rating_sum += r

    total_reviews = len(filtered_reviews)
    avg_rating = round(rating_sum / total_reviews, 1) if total_reviews > 0 else 0.0

    total_pages = max(1, (total_reviews + per_page - 1) // per_page)
    page = max(1, min(page, total_pages))

    start = (page - 1) * per_page
    end = start + per_page
    paginated_reviews = filtered_reviews[start:end]

    return render_template(
        "review.html",
        reviews=paginated_reviews,
        page=page,
        total_pages=total_pages,
        total_reviews=total_reviews,
        per_page=per_page,
        start_idx=start + 1 if total_reviews > 0 else 0,
        end_idx=min(end, total_reviews),
        avg_rating=avg_rating,
        rating_counts=rating_counts,
        selected_location=selected_location,
        selected_category=selected_category,
        selected_rating=selected_rating,
        with_photo=with_photo,
        selected_item_id=selected_item_id,
        sort_by=sort_by
    )

# 상품 등록 - 담당: 이다은 (로그인 체크: 이지원)
@app.route("/reg_items")
def reg_items():
    if 'id' not in session:
        flash("로그인이 필요합니다.")
        return redirect(url_for('login'))
    return render_template("reg_items.html")


# 리뷰 등록 - 담당: 황보희 (로그인 체크: 이지원)
@app.route("/reg_reviews/<item_id>")
def reg_reviews(item_id):
    if 'id' not in session:
        flash("로그인이 필요합니다.")
        return redirect(url_for('login'))
    item = DB.get_item_by_id(item_id)
    if item is None:
        flash("상품을 찾을 수 없습니다.")
        return redirect(url_for('view_list'))
    
    return render_template("reg_reviews.html", item_id=item_id, item=item)

# 리뷰 등록 POST (로그인 체크: 이지원)
@app.route("/reg_review_post/<item_id>", methods=['POST'])
def reg_review_post(item_id):
    if 'id' not in session:
        flash("로그인이 필요합니다.")
        return redirect(url_for('login'))
    
    item = DB.get_item_by_id(item_id)
    product_name = item.get('product_name') if item else "알 수 없는 상품"
    
    user_id = session['id']
    data = request.form

    # 여러 장의 파일을 리스트로 받기 (최대 5장) + 시간 접두사로 파일명 중복 방지
    files = request.files.getlist('picture')[:5]
    filenames = []

    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    for idx, file in enumerate(files):
        if file and file.filename != '':
            safe_name = secure_filename(file.filename)
            if '.' not in safe_name:
                ext = os.path.splitext(file.filename)[1].lower()
                safe_name = f"image{ext}"

            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"{timestamp}_{idx}_{safe_name}"
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            filenames.append(filename)

    DB.insert_review(data, item_id, product_name, filenames, user_id)
    
    return redirect(url_for('view_review', item_id=item_id))

# 리뷰 상세 - 담당 : 황보희
@app.route('/review_detail/<review_id>')
def review_detail(review_id):
    review = DB.get_review_by_id(review_id)
    if review is None:
        flash("리뷰를 찾을 수 없습니다.")
        return redirect(url_for('view_review'))

    item_id = review.get('item_id')
    item = DB.get_item_by_id(item_id) if item_id else {}

    return render_template(
        'review_detail.html',
        review=review,
        item=item or {},
        review_id=review_id
    )

# 상품 등록 POST 처리 + result.html - 담당: 이지원
@app.route("/result", methods=['POST'])
def result():
    if 'id' not in session:
        flash("로그인이 필요합니다.")
        return redirect(url_for('login'))
    if request.method == 'POST':
        product_name = request.form.get('product_name')
        seller_id = session['id']  # 1. 로그인한 아이디로 자동 지정
        price = request.form.get('price')
        address = request.form.get('address')
        status = request.form.get('status')
        email = request.form.get('email')
        
        # 사진 여러 장 받기 (최대 5장), 파일 이름은 UUID로 바꿔서 중복 방지
        files = request.files.getlist('picture')[:5]
        img_paths = []
        os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
        for file in files:
            if file and file.filename != '':
                ext = os.path.splitext(file.filename)[1].lower()
                filename = f"{uuid.uuid4().hex}{ext}"
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                img_paths.append("static/images/" + filename)
        
        # 2. DB에 저장할 데이터에도 로그인한 아이디를 덮어씌움
        form_data = request.form.to_dict()
        form_data['seller_id'] = seller_id
        form_data['email'] = session.get('email', '')
        item_id = DB.insert_item(product_name, form_data, img_paths)

        # 3. 등록한 상품의 상세 페이지로 이동 (새로고침해도 중복 등록되지 않도록 redirect)
        flash("상품이 등록됐어요!")
        return redirect(url_for('detail', item_id=item_id))

# 로그인 처리 - 담당: 이지원
@app.route("/login_confirm", methods=['POST'])
def login_user():
    id_ = request.form['id']
    pw = request.form['pw']
    pw_hash = hashlib.sha256(pw.encode('utf-8')).hexdigest()
    if DB.find_user(id_, pw_hash):
        session['id'] = id_
        user = DB.get_user(id_)
        session['nickname'] = user.get('nickname') if user else id_
        session.permanent = bool(request.form.get('remember'))
        session['email'] = user.get('email') if user else ''
        return redirect(url_for('index'))
    else:
        flash("Wrong ID or PW!")
        return render_template("login.html")


# 로그아웃 - 담당: 이지원
@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for('index'))


# 마이페이지 - 담당: 이지원
# 로그인 안 했으면 로그인 페이지로 보냄
@app.route("/mypage")
def mypage():
    if 'id' not in session:
        flash("로그인이 필요합니다.")
        return redirect(url_for('login'))

    my_id = session['id']
    user = DB.get_user(my_id)
    all_items = DB.get_items()

    # 1. 내가 등록한 상품
    my_items = {item_id: item for item_id, item in all_items.items()
                if str(item.get('seller_id', '')).lstrip('@') == my_id}

    # 2. 내가 작성한 리뷰 (리뷰 DB 함수 병합 전 에러 방지 처리)
    all_reviews = DB.get_reviews() if hasattr(DB, 'get_reviews') else {}
    my_reviews = {
        rev_id: rev for rev_id, rev in (all_reviews or {}).items()
        if str(rev.get('writer_id') or rev.get('user_id') or rev.get('id', '')).lstrip('@') == my_id
    }

    # 3. 좋아요 목록
    liked_items = {item_id: item for item_id, item in all_items.items()
                if DB.is_liked(item_id, my_id)}

    return render_template(
        "mypage.html",
        user=user,
        my_items=my_items,
        my_reviews=my_reviews,
        liked_items=liked_items
    )

# 상품 상세 - 담당: 이다은
@app.route("/detail/<item_id>")
def detail(item_id):
    item = DB.get_item_by_id(item_id)

    if item is None:
        return "상품을 찾을 수 없습니다.", 404

    return render_template(
        "item_detail.html",
        item=item,
        item_id=item_id,
        liked=DB.is_liked(item_id, session.get('id')),
        like_count=DB.get_like_count(item_id)
    )

# 좋아요 (AJAX) - 담당: 장예희
# 누를 때마다 좋아요 <-> 취소, 페이지 새로고침 없이 JSON으로 결과만 돌려줌
@app.route("/like/<item_id>", methods=['POST'])
def like(item_id):
    if not session.get('id'):
        return jsonify({"error": "login_required"}), 401
    liked = DB.toggle_like(item_id, session['id'])
    return jsonify({"liked": liked, "count": DB.get_like_count(item_id)})

if __name__ == "__main__":
    app.run(debug=True)
