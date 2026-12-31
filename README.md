# 🍽️ FoodVerse — Food Ordering System

FoodVerse is a full-stack Django web application for discovering local restaurants, browsing dishes, managing a shopping cart, paying securely via **Razorpay** or **Cash on Delivery**, tracking live order status, and posting photo reviews.

---

## ✨ Key Features

### 🔐 Authentication & Email Verification
- **Sign Up & Sign In** with full server-side and client-side validation (email format, 10-digit phone, username rules, password strength checklist, and duplicate checks).
- **Email Verification Before Account Creation** - verification emails are sent via Gmail SMTP (`food.verse.india.official@gmail.com`) with a signed, tamper-proof **24-hour link**. User and profile records are saved to the database **only after the email is verified**.
- **Resend Verification** workflow and clear inline error/warning/success alerts.
- **Isolated Admin Session** - custom `SeparateAdminSessionMiddleware` stores Django Admin logins in `admin_sessionid` (`Path=/admin/`) and storefront logins in `sessionid` (`Path=/`), so signing into `/admin/` never logs you into the website automatically.

### 🍕 Discovery & Browsing
- **Home Page** with hero search, dynamic categories, featured stats, and customer testimonials.
- **Menu (`/menu/`)** with keyword search, category filter pills, matching restaurants, and an animated empty state that suggests **5 popular picks** when no dishes match.
- **Popular Dishes (`/popular_dishes/`)** showcasing up to **12** top-rated & popular dishes in a responsive 3-column grid with category filters.
- **Restaurants (`/restaurant/`)** and per-restaurant menus (`/restaurant/view_menu/<id>`).
- **Categories (`/category/`)** with instant search filtering.

### 🛒 Cart, Address Book & Checkout
- **Shopping Cart (`/cart/`)** with quantity controls, item removal, **free-delivery progress bar**, 5% GST calculation, and live badge count.
- **Saved Delivery Addresses** - view, add, update, and switch default address (`/change_address/`, `/add_new_address/`, `/update_address/<id>`).
- **Checkout (`/checkout/`)** supporting:
  - **Cash On Delivery (COD)**
  - **Online Payment via Razorpay** (real Razorpay REST API order creation + HMAC-SHA256 signature verification; **zero extra SDK required**).
- **Deferred Order Creation on Online Payment** - cart items remain intact and no order is added to `My Orders` if payment is cancelled or fails. Items are cleared from the cart and the order is created **only after payment verification succeeds**.

### 📦 Orders, Tracking & Reviews
- **My Orders (`/my_orders/`)** with status badges, paid indicator, cancel option for unpaid pending/preparing orders, and review shortcuts.
- **Live Order Tracking (`/track_your_order/<id>`)** with step-by-step progress timeline and auto-refresh.
- **Customer Reviews (`/review_list`)** - add, edit, and delete star ratings and messages with multi-image uploads for delivered orders.

### 📱 Responsive Design & Info Pages
- Mobile-first responsive layouts across **desktop, tablet, and phone** (`<meta name="viewport">`, animated mobile navbar with backdrop & signed-in username card, responsive grids, and toast notifications).
- Static & dynamic info pages: **About Us**, **Contact Us**, **FAQs**, **Delivery Zones**, **Terms & Conditions**, and **Privacy Policy**.

---

## 🛠️ Tech Stack

- **Backend:** Python, Django 6.x
- **Database:** SQLite (default; compatible with PostgreSQL/MySQL)
- **Frontend:** HTML5, CSS3 (FoodVerse warm cream/espresso/orange theme), Bootstrap 5, Vanilla JavaScript
- **Payments:** Razorpay Checkout + REST API + HMAC-SHA256 verification
- **Email:** Gmail SMTP with TLS (`.env` configuration with console fallback)
- **Fonts:** Google Fonts (`Playfair Display` & `DM Sans`)

---

## 📂 Project Structure

```text
Food_Order/
├── Food_Order/          # Project settings, URLs, WSGI/ASGI, SeparateAdminSessionMiddleware
├── accounts/            # Auth, email verification, Profile model, static CSS/JS/Images
├── core/                # Home, About, Contact, FAQs, Delivery Zones, Terms, Privacy, navbar/footer
├── products/            # Category, Restaurant, Product models & browsing views
├── cart/                # Cart app
├── orders/              # Cart, Checkout, Razorpay payment, Order tracking, DeliveryAddress
├── review/              # Order reviews with ratings & image uploads
├── media/               # Uploaded product, restaurant, category, and review images
├── manage.py
├── .gitignore
└── .env                 # Local credentials (ignored by Git — do NOT commit)
```

---

## 🚀 Getting Started (Local Setup)

### 1. Clone the repository
```bash
git clone https://github.com/Manthan2468/FoodVerse-Food-Ordering-System.git
cd FoodVerse-Food-Ordering-System
```

### 2. Create & activate a virtual environment
```bash
python -m venv .venv
# Windows (PowerShell)
.\.venv\Scripts\Activate.ps1
# macOS / Linux
source .venv/bin/activate
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```
*(Optional: `pip install razorpay` — the app works with or without the SDK using Python's standard library.)*

### 4. Configure environment variables (`.env`)
Copy `.env.example` to `.env` in the project root (next to `manage.py`) and fill in your values:
```bash
cp .env.example .env
```
```env
SECRET_KEY=replace-with-a-strong-random-secret-key
DEBUG=True
ALLOWED_HOSTS=127.0.0.1,localhost
RAZORPAY_KEY_ID=rzp_test_your_key_id
RAZORPAY_KEY_SECRET=your_razorpay_key_secret
EMAIL_HOST_USER=your-email@gmail.com
EMAIL_HOST_PASSWORD=your-16-char-google-app-password
```
> Use a **Google App Password** (requires 2-Step Verification enabled). If `EMAIL_HOST_PASSWORD` is left blank, Django prints verification emails and links in your terminal.

### 5. Apply migrations & create an admin account
```bash
python manage.py migrate
python manage.py createsuperuser
```

### 6. Run the development server
```bash
python manage.py runserver
```
Open **`http://127.0.0.1:8000/`** in your browser.  
Admin panel: **`http://127.0.0.1:8000/admin/`**

---

## 🔗 Main Routes

| Route | Description |
| --- | --- |
| `/` | Home page |
| `/register/` | User registration with validation & email verification |
| `/login/` | User login |
| `/verify-email-sent/` | Verification email confirmation page |
| `/resend-verification/` | Resend verification link |
| `/menu/` | Full menu with search, category filters & suggestions |
| `/category/` | Browse food categories |
| `/popular_dishes/` | Top 12 popular & highest-rated dishes |
| `/restaurant/` | Partner restaurants list |
| `/restaurant/view_menu/<id>` | Restaurant-specific menu |
| `/cart/` | Shopping cart |
| `/checkout/` | Checkout & payment selection |
| `/place_order/` | COD confirmation or Razorpay Checkout |
| `/my_orders/` | Order history |
| `/track_your_order/<id>` | Live order tracking |
| `/change_address/` | Manage saved delivery addresses |
| `/add_new_address/` | Add a new delivery address |
| `/review_list` | My reviews |
| `/admin/` | Django Admin (isolated session) |

---

## 🔒 Security Notes

- Never commit `.env` or real API/SMTP secrets to GitHub (`.env` is listed in `.gitignore`).
- All sensitive settings (`SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `EMAIL_HOST_USER`, and `EMAIL_HOST_PASSWORD`) are loaded from environment variables (see `.env.example`).
- Set `DEBUG=False` and configure `SECRET_KEY` and `ALLOWED_HOSTS` before deploying to production.

---

## 👤 Author

**Manthan Beladiya**  
- GitHub: [@Manthan2468](https://github.com/Manthan2468)  
- Contact: `food.verse.india.official@gmail.com`

---

## 📄 License

This project is licensed under the [MIT License](LICENSE).
