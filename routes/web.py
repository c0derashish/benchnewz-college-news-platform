import random
import time

import markdown
from flask import jsonify, redirect, render_template, request, session, url_for
from sqlalchemy import and_, case, func
from werkzeug.security import check_password_hash, generate_password_hash

from models import Comment, Follow, Post, PostReaction, Report, User
from services.auth import (
    current_user,
    establish_session,
    get_user_by_id,
    normalize_uuid,
    sync_user_from_supabase_claims,
    verify_supabase_jwt,
)
from services.config import ALLOWED_DOMAINS, OTPEXPIRYSECONDS, SUPABASE_JWT_CONFIGURED
from services.content import process_post_content, sanitize_headings
from services.email import send_otp_email
from services.extensions import db
from services.media import parse_media
from services.validation import is_valid_email, validate_password


def register_routes(app):
    @app.route('/')
    def index():
        if 'otp' in session:
            session.pop('otp', None)
            session.pop('otp_time', None)
            session.pop('pending_user', None)
        if current_user():
            return redirect(url_for('feed'))
        return render_template('login.html')

    @app.route('/login', methods=['POST'])
    def login():
        if 'otp' in session:
            session.pop('otp', None)
            session.pop('otp_time', None)
            session.pop('pending_user', None)
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')

        if not password:
            return render_template('login.html', error='Password is required')

        user = None
        if username:
            user = User.query.filter(func.lower(User.username) == username.lower()).first()
        elif email:
            user = User.query.filter_by(email=email).first()
        else:
            return render_template('login.html', error='Enter either your email or username')

        if user and check_password_hash(user.password_hash, password):
            establish_session(user)
            return redirect(url_for('feed'))
        return render_template('login.html', error = 'Invalid credentials')

    @app.route('/signup', methods=['GET', 'POST'])
    def signup():

        if 'otp' in session:

            if request.method == 'GET':
                return render_template('signup.html', verify=True)

            if request.method == 'POST':
                entered_otp = request.form['otp'].strip()
                stored_otp  = session.get('otp')
                otp_time    = session.get('otp_time', 0)

                if time.time() - otp_time > OTPEXPIRYSECONDS:
                    session.pop('otp', None)
                    session.pop('otp_time', None)
                    session.pop('pending_user', None)
                    return render_template('signup.html', verify=False, error='OTP expired. Please signup again.')

                if entered_otp == stored_otp:
                    session.pop('otp', None)
                    session.pop('otp_time', None)
                    data = session.get('pending_user')

                    user = User(**data)
                    db.session.add(user)
                    db.session.commit()
                    return redirect(url_for('index'))
                else:
                    session.pop('otp', None)
                    session.pop('otp_time', None)
                    session.pop('pending_user', None)
                    return render_template('signup.html', verify=False, error='Invalid OTP. Please try again.')

        else:
            if request.method == 'POST':

                name = request.form['name']
                username = request.form['username'].strip()
                email = request.form['email'].strip().lower()

                domain = email.split('@')[-1].strip().lower()
                print("EMAIL:", email)
                print("DOMAIN:", domain)
                print("ALLOWED:", ALLOWED_DOMAINS)
                print("CHECK:", domain in ALLOWED_DOMAINS)
                if (email.split('@')[-1].lower().strip() not in ALLOWED_DOMAINS):
                    return render_template('signup.html', error="Email domain not allowed")
            
                if not is_valid_email(email):
                    return render_template('signup.html', error="Invalid email format")

                password_error = validate_password(request.form['password'])
                if password_error:
                    return render_template('signup.html', error=password_error)

                password_hash = generate_password_hash(request.form['password'])

                if User.query.filter_by(email=email).first():
                    return render_template('signup.html', error="User already exists")

                if User.query.filter_by(username=username).first():
                    return render_template('signup.html', error="Username already taken")

                role = request.form.get('role')

                user = User(
                    name=name,
                    username=username,
                    email=email,
                    password_hash=password_hash,
                    role=role
                )

                if role == "reporter":
                    otp = str(random.randint(100000, 999999))
                    session['otp'] = otp
                    session['otp_time'] = time.time()
                    session['pending_user'] = {
                        "name": name,
                        "username": username,
                        "email": email,
                        "password_hash": password_hash,
                        "role": role
                    }

                    try:
                        send_otp_email(user.email, otp, name=name)
                    except Exception:
                        session.clear()
                        return render_template('signup.html', error='Unable to send OTP. Please contact Admin.')

                    return render_template('signup.html', verify=True)

                else:
                    db.session.add(user)
                    db.session.commit()
                    return redirect(url_for('index'))

            return render_template('signup.html')

    @app.route('/signup/o')
    def o():
        session.pop('otp', None)
        session.pop('otp_time', None)
        session.pop('pending_user', None)
        return redirect(url_for('signup'))
    

    OTP_EXPIRY = 300

    @app.route('/fp', methods=['GET', 'POST'])
    def fp():

        # STEP 0 → Show email input
        if request.method == 'GET':
            return render_template('fp.html', verify=0)

        # STEP 1 → Email submitted → send OTP
        if 'otp' not in session and 'fp_user' not in session:
            email = request.form.get('email', '').strip().lower()

            user = User.query.filter_by(email=email).first()
            if not user:
                return render_template('fp.html', verify=0, error="Email not found")

            otp = str(random.randint(100000, 999999))

            session['otp'] = otp
            session['otp_time'] = time.time()
            session['fp_user'] = user.id

            try:
                send_otp_email(email, otp, name=user.name)
            except Exception:
                return render_template('fp.html', verify=0, error="Failed to send OTP")

            return render_template('fp.html', verify=1)

        # STEP 2 → OTP verification
        if 'otp' in session and 'fp_user' in session:
            entered_otp = request.form.get('otp')

            if time.time() - session['otp_time'] > OTP_EXPIRY:
                session.clear()
                return render_template('fp.html', verify=0, error="OTP expired")

            if entered_otp == session['otp']:
                session.pop('otp')  # OTP done
                return render_template('fp.html', verify=2)
            else:
                session.pop('otp')
                return render_template('fp.html', verify=1, error="Invalid OTP")

        # STEP 3 → Reset password
        if 'fp_user' in session:
            password = request.form.get('password')

            password_error = validate_password(password)
            if password_error:
                return render_template('fp.html', verify=2, error=password_error)

            user = get_user_by_id(session['fp_user'])
            user.password_hash = generate_password_hash(password)

            db.session.commit()
            session.clear()

            return redirect(url_for('index'))

        return redirect(url_for('index'))


    @app.route('/cr', methods=['GET', 'POST'])
    def cr():

        # STEP 0 → Show email input
        if request.method == 'GET':
            return render_template('cr.html', verify=0)

        # STEP 1 → Email submitted → send OTP
        if 'otp' not in session and 'cr_user' not in session:
            email = request.form.get('email', '').strip().lower()

            user = User.query.filter_by(email=email).first()
            if not user:
                return render_template('cr.html', verify=0, error="Email not found")

            otp = str(random.randint(100000, 999999))

            session['otp'] = otp
            session['otp_time'] = time.time()
            session['cr_user'] = user.id

            try:
                send_otp_email(email, otp, name=user.name)
            except Exception:
                return render_template('cr.html', verify=0, error="Failed to send OTP")

            return render_template('cr.html', verify=1)

        # STEP 2 → OTP verification
        if 'otp' in session and 'cr_user' in session:
            entered_otp = request.form.get('otp')

            if time.time() - session['otp_time'] > OTP_EXPIRY:
                session.clear()
                return render_template('cr.html', verify=0, error="OTP expired")

            if entered_otp == session['otp']:
                session.pop('otp')  # OTP done
                return render_template('cr.html', verify=2)
            else:
                session.pop('otp')
                return render_template('cr.html', verify=1, error="Invalid OTP")

        # STEP 3 → change role
        if 'cr_user' in session:
            role = request.form.get('role')

            user = get_user_by_id(session['cr_user'])
            user.role = role

            db.session.commit()
            session.clear()

            return redirect(url_for('cr'))

        return redirect(url_for('cr'))

    @app.route('/deleteAcc', methods=['GET'])
    def delete_account_page():
        if not current_user():
            return redirect(url_for('index'))

        return render_template('da.html')

    @app.route('/da', methods=['POST'])
    def da():
        user = current_user()
        if not user:
            return redirect(url_for('index'))

        password = request.form.get('password')

        if not user or not check_password_hash(user.password_hash, password):
            return render_template('myprofile.html', error="Incorrect password")

        db.session.delete(user)
        db.session.commit()

        session.clear()

        return redirect(url_for('index'))

    
    @app.route('/check-username')
    def check_username():
        username = request.args.get('username', '').strip().lower()

        if not username:
            return {'available': False}

        user = User.query.filter(func.lower(User.username) == username.lower()).first()

        print("Checking username:", username)
        print("User found:", user)

        return {'available': user is None}

    @app.route('/logout')
    def logout():
        session.clear()
        return redirect(url_for('index'))

    @app.route('/auth/supabase/session', methods=['POST'])
    def supabase_session_login():
        if not SUPABASE_JWT_CONFIGURED:
            return jsonify({
                "error": "Supabase JWT verification is not configured",
                "required": ["SUPABASE_URL or SUPABASE_JWT_SECRET"]
            }), 503

        access_token = (request.get_json(silent=True) or {}).get("access_token")
        claims = verify_supabase_jwt(access_token)
        if not claims:
            return jsonify({"error": "Invalid Supabase token"}), 401

        user = sync_user_from_supabase_claims(claims)
        if not user:
            return jsonify({"error": "Unable to sync Supabase user"}), 400

        establish_session(user, access_token)
        return jsonify({
            "status": "ok",
            "user": {
                "id": user.id,
                "username": user.username,
                "role": user.role
            }
        })

    @app.route('/feed')
    def feed():
        user = current_user()
        if not user:
            return redirect(url_for('index'))

        posts = Post.query.filter_by(status="approved")\
            .order_by(Post.created_at.desc())\
            .all()

        like_counts = dict(
            db.session.query(
                PostReaction.post_id,
                func.count().label('count')
            )
            .filter(PostReaction.reaction_type == 'like')
            .group_by(PostReaction.post_id)
            .all()
        )

        liked_posts = set(
            r.post_id for r in PostReaction.query.filter_by(
                user_id=user.id,
                reaction_type='like'
            ).all()
        )

        posts_data = []
        for post in posts:
            processed = process_post_content(post.content)
            posts_data.append({
                'post': post,
                'like_count': like_counts.get(post.id, 0),
                'is_liked': post.id in liked_posts,
                'pcontent': processed['full'],
                'pcontent_short': processed['short'],
                'is_long': processed['is_long'],
                'ptitle': markdown.markdown(sanitize_headings(post.title))
            })

        return render_template(
            'feed.html',
            posts=posts_data,
            username=user.username,
            role=user.role
        )

    @app.route('/post', methods=['GET', 'POST'])
    def post():
        user = current_user()
        if not user:
            return redirect(url_for('index'))

        if user.role not in ["reporter", "admin"]:
            return redirect(url_for('index'))

        # if not user.is_verified:
        #     return "Verify your account first", 403

        if request.method == 'POST':
            title = request.form['title']
            link = request.form.get('link')
            content = request.form['content']
            media_type = request.form.get('mediaType')
            media_html = parse_media(link, media_type) if link else None
            post = Post(title=title, link=link, content=content, media_html=media_html, mediaType=media_type, author_id=user.id)
            db.session.add(post)
            db.session.commit()
            return redirect(url_for('feed'))
        return render_template('post.html', role=user.role)

    @app.route('/search', methods=['GET'])
    def search():
        user = current_user()
        if not user:
            return redirect(url_for('index'))

        query = request.args.get('q', '').strip()

        if not query:
            return render_template('search.html', role=user.role)

        user_matches = User.query.filter(User.username.ilike(f'%{query}%')).order_by(case(
                        (User.username.ilike(f'{query}%'), 0),
                        else_=1
                    ),
                    User.username.asc()
                ).limit(10).all()

        posts = Post.query.filter(
            Post.status == "approved",
            and_(
                Post.title.ilike(f'%{query}%'),
                Post.content.ilike(f'%{query}%')
            )
        ).order_by(case(
                    (Post.title.ilike(f'{query}%'), 0),   # title starts with query  → highest
                    (Post.title.ilike(f'%{query}%'), 1),   # query in title           → second
                    (Post.content.ilike(f'%{query}%'), 2), # query only in content    → third
                    else_=3
                ), Post.created_at.desc()).limit(10).all()

        like_counts = dict(
            db.session.query(
                PostReaction.post_id,
                func.count().label('count')
            )
            .filter(PostReaction.reaction_type == 'like')
            .group_by(PostReaction.post_id)
            .all()
        )

        liked_posts = set(
            r.post_id for r in PostReaction.query.filter_by(
                user_id=user.id,
                reaction_type='like'
            ).all()
        )

        posts_data = []
        for post in posts:
            processed = process_post_content(post.content)
            posts_data.append({
                'post': post,
                'like_count': like_counts.get(post.id, 0),
                'is_liked': post.id in liked_posts,
                'pcontent': processed['full'],
                'pcontent_short': processed['short'],
                'is_long': processed['is_long'],
                'ptitle': markdown.markdown(sanitize_headings(post.title))
            })

        if not posts and not user_matches:
            return render_template(
                'search.html',
                posts=0,
                username=user.username,
                role=user.role,
                query=query,
                user_matches=0
            )

        return render_template(
            'search.html',
            posts=posts_data,
            username=user.username,
            role=user.role,
            query=query,
            user_matches=user_matches
        )


    @app.route('/post/<string:post_id>/react', methods=['POST'])
    def react_post(post_id):
        user = current_user()
        normalized_post_id = normalize_uuid(post_id)
        if not user:
            return jsonify({'error': 'Unauthorized'}), 401
        if not normalized_post_id:
            return jsonify({'error': 'Invalid post id'}), 400
        reaction_type = request.json.get('type')  # 'like' or 'report'

        reaction = PostReaction.query.filter_by(
            post_id=normalized_post_id,
            user_id=user.id
        ).first()

        if reaction:
            # SAME reaction → remove (toggle)
            if reaction.reaction_type == reaction_type:
                db.session.delete(reaction)
                action = 'removed'

            # DIFFERENT reaction → update
            else:
                reaction.reaction_type = reaction_type
                action = 'updated'
        else:
            # No reaction yet → create
            reaction = PostReaction(
                post_id=normalized_post_id,
                user_id=user.id,
                reaction_type=reaction_type
            )
            db.session.add(reaction)
            action = 'added'

        db.session.commit()

        # Count likes
        likes = PostReaction.query.filter_by(
            post_id=normalized_post_id,
            reaction_type='like'
        ).count()

        return jsonify({
            'status': action,
            'likes': likes
        })

    @app.route('/post/<string:post_id>/report', methods=['POST'])
    def report_post(post_id):
        user = current_user()
        normalized_post_id = normalize_uuid(post_id)
        if not user:
            return jsonify({'error': 'Unauthorized'}), 401
        if not normalized_post_id:
            return jsonify({'error': 'Invalid post id'}), 400

        # Prevent duplicate reports
        existing = Report.query.filter_by(
            post_id=normalized_post_id,
            user_id=user.id
        ).first()

        if existing:
            return jsonify({'status': 'already_reported'})

        report = Report(post_id=normalized_post_id, user_id=user.id)
        db.session.add(report)

        # Count reports
        report_count = Report.query.filter_by(post_id=normalized_post_id).count()

        post = db.session.get(Post, normalized_post_id)
        if not post:
            return jsonify({'error': 'Post not found'}), 404

        # Threshold logic (IMPORTANT)
        if report_count >= 3:
            post.status = 'reported'

        db.session.commit()

        return jsonify({
            'status': 'reported',
            'reports': report_count
        })

    @app.route('/post/<string:post_id>/comment', methods=['POST'])
    def comment_on_post(post_id):
        user = current_user()
        normalized_post_id = normalize_uuid(post_id)
        if not user:
            return jsonify({"status": "error", "message": "Unauthorized"}), 403
        if not normalized_post_id:
            return jsonify({"status": "error", "message": "Invalid post id"}), 400

        content = request.form['content']
        comment = Comment(post_id=normalized_post_id, user_id=user.id, content=content)
        db.session.add(comment)
        db.session.commit()
        return jsonify({"status": "success"})

    @app.route('/profile/<string:username>')
    def profile(username):
        user = User.query.filter_by(username=username).first()

        if not user:
            return "User not found", 404

        # Optional: fetch user's posts
        posts = Post.query.filter_by(author_id=user.id, status='approved').order_by(Post.created_at.desc()).all()

        like_counts = dict(
            db.session.query(
                PostReaction.post_id,
                func.count().label('count')
            )
            .filter(PostReaction.reaction_type == 'like')
            .group_by(PostReaction.post_id)
            .all()
        )

        liked_posts = set(
            r.post_id for r in PostReaction.query.filter_by(
                user_id=user.id,
                reaction_type='like'
            ).all()
        )

        posts_data = []
        for post in posts:
            processed = process_post_content(post.content)
            posts_data.append({
                'post': post,
                'like_count': like_counts.get(post.id, 0),
                'is_liked': post.id in liked_posts,
                'pcontent': processed['full'],
                'pcontent_short': processed['short'],
                'is_long': processed['is_long'],
                'ptitle': markdown.markdown(sanitize_headings(post.title))
            })

        return render_template(
            'profile.html',
            user=user,
            posts=posts_data,
            username=current_user().username if current_user() else "",
            role=current_user().role if current_user() else "user"
        )

        # return render_template('profile.html', user=user, posts=posts)

    @app.route('/myprofile')
    def myprofile():
        user = current_user()
        if not user:
            return redirect(url_for('index'))
        posts = Post.query.filter_by(author_id=user.id).order_by(Post.created_at.desc()).all()
        like_counts = dict(
            db.session.query(
                PostReaction.post_id,
                func.count().label('count')
            )
            .filter(PostReaction.reaction_type == 'like')
            .group_by(PostReaction.post_id)
            .all()
        )

        liked_posts = set(
            r.post_id for r in PostReaction.query.filter_by(
                user_id=user.id,
                reaction_type='like'
            ).all()
        )

        posts_data = []
        for post in posts:
            processed = process_post_content(post.content)
            posts_data.append({
                'post': post,
                'like_count': like_counts.get(post.id, 0),
                'is_liked': post.id in liked_posts,
                'pcontent': processed['full'],
                'pcontent_short': processed['short'],
                'is_long': processed['is_long'],
                'ptitle': markdown.markdown(sanitize_headings(post.title))
            })

        return render_template('myprofile.html', user=user, name=user.name, username=user.username, email=user.email, role=user.role, date_joined=user.created_at.strftime('%d %b, %Y'), posts=posts_data, followers=len(user.followers), following=len(user.following), postUnderReview=Post.query.filter_by(author_id=user.id, status="pending").count(), postRejected=Post.query.filter_by(author_id=user.id, status="rejected").count(), postApproved=Post.query.filter_by(author_id=user.id, status="approved").count())

    @app.route('/follow/<string:user_id>', methods=['POST'])
    def follow_user(user_id):
        user = current_user()
        following_id = normalize_uuid(user_id)
        if not user:
            return jsonify({"status": "error", "message": "Unauthorized"}), 403
        if not following_id:
            return jsonify({"status": "error", "message": "Invalid user id"}), 400

        existing_follow = Follow.query.filter_by(follower_id=user.id, following_id=following_id).first()
        if existing_follow:
            db.session.delete(existing_follow)
            db.session.commit()
            return jsonify({"status": "unfollowed"})
        else:
            new_follow = Follow(follower_id=user.id, following_id=following_id)
            db.session.add(new_follow)
            db.session.commit()
            return jsonify({"status": "followed"})

    @app.route('/adminPanel')
    def adminPanel():
        user = current_user()
        if not user or user.role != 'admin':
            return redirect(url_for('index'))

        posts = Post.query.filter(Post.status.notin_(["approved", "rejected"])).order_by(Post.status.desc(), Post.created_at.desc()).all()

        like_counts = dict(
            db.session.query(
                PostReaction.post_id,
                func.count().label('count')
            )
            .filter(PostReaction.reaction_type == 'like')
            .group_by(PostReaction.post_id)
            .all()
        )

        liked_posts = set(
            r.post_id for r in PostReaction.query.filter_by(
                user_id=user.id,
                reaction_type='like'
            ).all()
        )

        posts_data = []
        for post in posts:
            processed = process_post_content(post.content)
            posts_data.append({
                'post': post,
                'like_count': like_counts.get(post.id, 0),
                'is_liked': post.id in liked_posts,
                'pcontent': processed['full'],
                'pcontent_short': processed['short'],
                'is_long': processed['is_long'],
                'ptitle': markdown.markdown(sanitize_headings(post.title))
            })

        return render_template('adminPanel.html', posts=posts_data, username=user.username, role=user.role)

    @app.route('/adminPanel/approve/<string:id>', methods=['POST'])
    def approve_post(id):
        user = current_user()
        post_id = normalize_uuid(id)
        if not user or user.role != 'admin':
            return redirect(url_for('feed'))
        if not post_id:
            return redirect(url_for('adminPanel'))

        post = db.session.get(Post, post_id)
        if not post:
            return redirect(url_for('adminPanel'))
        post.status = "approved"
        post.reviewed_by = user.id

        Report.query.filter_by(post_id=post_id).delete()

        db.session.commit()

        return redirect(url_for('adminPanel'))


    @app.route('/adminPanel/reject/<string:id>', methods=['POST'])
    def reject_post(id):
        user = current_user()
        post_id = normalize_uuid(id)
        if not user or user.role != 'admin':
            return redirect(url_for('feed'))
        if not post_id:
            return redirect(url_for('adminPanel'))

        post = db.session.get(Post, post_id)
        if not post:
            return redirect(url_for('adminPanel'))
        post.status = "rejected"
        post.reviewed_by = user.id

        Report.query.filter_by(post_id=post_id).delete()

        db.session.commit()

        return redirect(url_for('adminPanel'))

