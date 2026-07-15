from flask import Flask, flash , render_template , request , redirect , url_for , session
from config import Config
from models import db , User ,Trek , Booking


app = Flask(__name__)
app.config["SECRET_KEY"] = "trek_management_secret"
app.config.from_object(Config)

db.init_app(app)


@app.route("/")
def home():
    return render_template("index.html")

#authentication routes 
@app.route("/register", methods=["GET" , "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username")
        email = request.form.get("email")
        password = request.form.get("password")
        role = request.form.get("role", "user")  
        phone = request.form.get("phone")
        approved = role != "staff"
        blacklisted = False
        new_user = User(username=username, email=email, password=password, role=role, approved=approved, blacklisted=blacklisted , phone_number=phone)
        db.session.add(new_user)
        db.session.commit()
        flash("Registration successful! Please login.", "success")
        return redirect(url_for("login"))
    return render_template("register.html")


@app.route("/login", methods=["GET" , "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        user = User.query.filter_by(username=username).first()
        if user and user.password == password:
            if user.blacklisted:
                flash("Your account has been blacklisted by the admin.", "danger")
                return redirect(url_for("login"))
            session["user_id"] = user.id
            session["role"] = user.role
            session["username"] = user.username
            if user.role == "admin":
                return redirect(url_for("admin_dashboard"))
            elif user.role == "staff":
                if user.approved:
                    session["user_id"] = user.id
                    session["role"] = user.role
                    return redirect(url_for("staff_dashboard", staff_id=user.id))
                flash("Your account is waiting for admin approval.", "warning")
                return redirect(url_for("login"))
            else:
                return redirect(url_for("user_dashboard"))
        flash("Invalid username or password.", "danger")
        return redirect(url_for("login"))
    return render_template("login.html")


   
@app.route("/logout")
def logout():

    session.clear()
    flash("You have been logged out.", "success")
    
    return redirect(url_for("login"))
     
     
@app.route("/user_dashboard")
def user_dashboard():

    if "user_id" not in session:
        return redirect(url_for("login"))

    user = User.query.get(session["user_id"])

    return render_template(
        "user_dashboard.html",
        username=user.username
    )
    
    
                
@app.route("/profile", methods=["GET", "POST"])
def profile():

    if "user_id" not in session:
        return redirect(url_for("login"))

    user = User.query.get(session["user_id"])

    if request.method == "POST":

        user.username = request.form.get("username")
        user.email = request.form.get("email")
        user.phone_number = request.form.get("phone_number")

        db.session.commit()
        flash("Profile updated successfully!", "success")
        return redirect(url_for("profile"))

    return render_template(
        "profile.html",
        user=user
    )



@app.route("/treks")
def treks():

    search = request.args.get("search")
    difficulty = request.args.get("difficulty")
    location = request.args.get("location")
    
    query = Trek.query

    if search:

        if search.isdigit():
            query = query.filter(Trek.id == int(search))
        else:
            query = query.filter(Trek.name.contains(search))

    if difficulty:
        query = query.filter(Trek.difficulty == difficulty)

    if location:
        query = query.filter(Trek.location.contains(location))

    treks = query.all()

    return render_template(
        "treks.html",
        treks=treks
    )
    
    
@app.route("/users")
def users():

    search = request.args.get("search")

    query = User.query

    if search:

        if search.isdigit():

            query = query.filter(User.id == int(search))

        else:

            query = query.filter(User.username.contains(search))

    users = query.all()

    return render_template(
        "users.html",
        users=users
    )
    
    



@app.route("/book_trek/<int:trek_id>")
def book_trek(trek_id):
    if "user_id" not in session:
        flash("Please login first.", "warning")
        return redirect(url_for("login"))

    trek = Trek.query.get_or_404(trek_id)

    return render_template(
        "book_trek.html",
        trek=trek
    )
    
    

@app.route("/confirm_booking/<int:trek_id>", methods=["POST"])
def confirm_booking(trek_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    trek = Trek.query.get(trek_id)

    if trek.status != "Open":
        flash("This trek is not open for booking.", "warning")
        return redirect(url_for("treks"))

    if trek.available_slots <= 0:
        flash("No slots available.", "warning")
        return redirect(url_for("treks"))

    existing_booking = Booking.query.filter_by(
        user_id=session["user_id"],
        trek_id=trek.id
    ).first()

    if existing_booking:
        flash("You have already booked this trek.", "warning")
        return redirect(url_for("treks"))

    booking = Booking(
        user_id=session["user_id"],
        trek_id=trek.id,
        status="Booked"
    )

    db.session.add(booking)

    trek.available_slots -= 1

    db.session.commit()
    flash("Booking confirmed!", "success")

    return redirect(url_for("mybookings", user_id=session["user_id"]))



@app.route("/mybookings/<int:user_id>")
def mybookings(user_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    bookings = Booking.query.filter_by(
        user_id=user_id
    ).all()

    return render_template(
        "my_bookings.html",
        bookings=bookings
    )
    
    
@app.route("/admin_dashboard")
def admin_dashboard():
    if session.get("role") != "admin":
        flash("Access Denied", "warning")
        return redirect(url_for("treks"))

    total_treks = Trek.query.count()
    total_users = User.query.filter_by(role="user").count()
    total_staff = User.query.filter_by(role="staff").count()
    total_bookings = Booking.query.count()

    return render_template(
        "admin_dashboard.html",
        total_treks=total_treks,
        total_users=total_users,
        total_staff=total_staff,
        total_bookings=total_bookings
    )
    
    
    
@app.route("/approve_staff")
def approve_staff():

    pending_staff = User.query.filter_by(
        role="staff",
        approved=False
    ).all()

    return render_template(
        "approve_staff.html",
        pending_staff=pending_staff
    )

@app.route("/approve/<int:id>")
def approve(id):

    staff = User.query.get(id)

    staff.approved = True

    db.session.commit()
    
    flash("Staff approved successfully!", "success")

    return redirect(url_for("approve_staff"))



@app.route("/assign_staff/<int:trek_id>", methods=["GET", "POST"])
def assign_staff(trek_id):

    trek = Trek.query.get(trek_id)

    if request.method == "POST":

        staff_id = request.form.get("staff_id")

        trek.assigned_staff_id = int(staff_id)

        db.session.commit()
        
        flash("Staff assigned successfully!", "success")

        return redirect(url_for("treks"))

    staff = User.query.filter_by(role="staff", approved=True).all()
     
    return render_template(
        "assign_staff.html",
        trek=trek,
        staff=staff
    )
    
@app.route("/blacklist/<int:user_id>")
def blacklist(user_id):

    user = User.query.get(user_id)

    if user:
        user.blacklisted = True
        db.session.commit()
        flash("User blacklisted successfully!", "success")
        

    return redirect(url_for("admin_dashboard"))
    
    

    
@app.route("/add_trek", methods=["GET" , "POST"])
def add_trek():
    if session.get("role") != "admin":
        flash("Access Denied", "warning")
        return redirect(url_for("treks"))
    if request.method == "POST":
        name = request.form.get("name")
        location = request.form.get("location")
        difficulty = request.form.get("difficulty")
        duration = request.form.get("duration")
        available_slots = request.form.get("available_slots")
        start_date = request.form.get("start_date")
        end_date = request.form.get("end_date")
        description = request.form.get("description")
        image_url = request.form.get("image_url")
        new_trek = Trek(
            name=name,
            location=location,
            difficulty=difficulty,
            duration=int(duration),
            available_slots=int(available_slots),
            start_date=start_date,
            end_date=end_date,
            description=description,
            image_url=image_url

        )
        db.session.add(new_trek)
        db.session.commit()
        flash("Trek added successfully!", "success")
        return redirect(url_for("treks"))
    return render_template("add_trek.html")


    
@app.route("/edit_trek/<int:trek_id>", methods=["GET", "POST"])
def edit_trek(trek_id):

    trek = Trek.query.get(trek_id)
    if session.get("role") != "admin":
        flash("Access Denied", "warning")
        return redirect(url_for("login"))

    if request.method == "POST":

        trek.name = request.form.get("name")
        trek.location = request.form.get("location")
        trek.difficulty = request.form.get("difficulty")
        trek.duration = request.form.get("duration")
        trek.available_slots = request.form.get("available_slots")
        trek.status = request.form.get("status")

        db.session.commit()
        flash("Trek updated successfully!", "success")

        return redirect(url_for("treks"))

    return render_template(
        "edit_trek.html",
        trek=trek
    )
    
       
@app.route("/delete_trek/<int:trek_id>")
def delete_trek(trek_id):
    if session.get("role") != "admin":
        flash("Access Denied", "warning")
        return redirect(url_for("login"))
    trek = Trek.query.get(trek_id)

    if trek:
        
        Booking.query.filter_by(trek_id=trek.id).delete()
        db.session.delete(trek)
        db.session.commit()
        flash("Trek deleted successfully!", "success")
        return redirect(url_for("treks"))

    return redirect(url_for("treks"))

@app.route("/all_bookings")
def all_bookings():

    bookings = Booking.query.all()

    return render_template(
        "all_bookings.html",
        bookings=bookings
    )
    
@app.route("/staff_dashboard/<int:staff_id>")
def staff_dashboard(staff_id):
    if session.get("role") != "staff":
        flash("Access Denied", "warning")
        return redirect(url_for("login"))

    staff = User.query.get(session["user_id"])

    assigned_treks = Trek.query.filter_by(
        assigned_staff_id=staff.id
    ).all()
   
    return render_template(
        "staff_dashboard.html",
        staff=staff,
        treks=assigned_treks
    )
    

@app.route("/update_trek/<int:trek_id>", methods=["GET","POST"])
def update_trek(trek_id):

    if session.get("role") != "staff":
        flash("Access Denied", "warning")
        return redirect(url_for("login"))

    trek = Trek.query.get(trek_id)

    if trek.assigned_staff_id != session["user_id"]:
        flash("You are not assigned to this trek.", "warning")
        return redirect(url_for("treks"))

    if request.method == "POST":

        trek.available_slots = int(request.form.get("available_slots"))
        trek.status = request.form.get("status")

        db.session.commit()
        flash("Trek updated successfully!", "success")

        return redirect(
            url_for(
                "staff_dashboard",
                staff_id=session["user_id"]
            )
        )

    return render_template(
        "update_trek.html",
        trek=trek
    )
    
@app.route("/participants/<int:trek_id>")
def participants(trek_id):

    if session.get("role") != "staff":
        return redirect(url_for("login"))

    trek = Trek.query.get_or_404(trek_id)

    bookings = Booking.query.filter_by(
        trek_id=trek.id,
        status="Booked"
    ).all()

    return render_template(
        "participants.html",
        trek=trek,
        bookings=bookings
    )
    
    
@app.route("/history")
def history():

    completed = Trek.query.filter_by(
        status="Completed"
    ).all()

    bookings = Booking.query.all()

    return render_template(
        "history.html",
        treks=completed,
        bookings=bookings
    )
   
   
    
@app.route("/edit_profile/<int:user_id>", methods=["GET","POST"])
def edit_profile(user_id):

    user = User.query.get(user_id)

    if request.method == "POST":

        user.username = request.form.get("username")
        user.email = request.form.get("email")
        user.phone_number = request.form.get("phone_number")

        db.session.commit()
        flash("Profile updated successfully!", "success")
        return redirect(url_for("user_dashboard"))

    return render_template(
        "edit_profile.html",
        user=user
    )
    
    
with app.app_context():
    db.create_all()
    admin = User.query.filter_by(username="admin").first()

    if not admin:
        admin = User(
            username="admin",
            email="admin@gmail.com",
            password="admin123",
            role="admin",
            approved=True
        )

        db.session.add(admin)
        db.session.commit()
if __name__ == "__main__":
    app.run(debug=True)
    