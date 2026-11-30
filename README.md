# SmartRation

A shop dashboard for ration slot bookings, queue management, stock updates, and a Telegram bot. The Vercel version uses Python Functions, Postgres, signed shopkeeper sessions, and Telegram webhooks.

## Deploy to Vercel

### 1. Push this project to GitHub

Create a GitHub repository and push the project folder. The real `.env` file and local `data.json` are excluded by `.gitignore`; keep those exclusions and never commit secrets.

### 2. Import it in Vercel

In Vercel, choose **Add New → Project**, import the GitHub repository, and deploy it with the **Other** framework preset. Leave the build command and output directory empty. Vercel serves the dashboard files and the Python functions in `api/`.

### 3. Connect Postgres

From the Vercel project, open **Storage** or **Marketplace** and connect a Postgres provider. The app accepts `DATABASE_URL`, or `DATABASE_POSTGRES_URL` when using the Vercel Supabase integration with the `DATABASE` prefix. The app creates its tables and sample shop data on first use.

### 4. Add Production environment variables

In **Project Settings → Environment Variables**, add these for **Production**:

| Name | Value |
| --- | --- |
| `DATABASE_URL` or `DATABASE_POSTGRES_URL` | Postgres connection string from the provider (the Vercel Supabase integration creates `DATABASE_POSTGRES_URL` with the `DATABASE` prefix) |
| `SHOPKEEPER_USERNAME` | Username you choose for the shopkeeper |
| `SHOPKEEPER_PASSWORD` | A strong password you choose |
| `SESSION_SECRET` | A private random value; generate with `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `TELEGRAM_BOT_TOKEN` | The token from BotFather |
| `TELEGRAM_WEBHOOK_SECRET` | A private random value from `python -c "import secrets; print(secrets.token_urlsafe(32))"` |
| `APP_BASE_URL` | Your production URL, such as `https://your-project.vercel.app` |

Keep the token and secrets in Vercel's environment variable settings, not in source code or GitHub. If you don't know the final URL yet, deploy once, copy the production domain Vercel assigned, add it as `APP_BASE_URL`, then redeploy so the production functions receive all variables.

### 5. Sign in and connect Telegram

Open `https://your-project.vercel.app/login` and sign in with the shopkeeper username and password you configured. In **Settings → Telegram bot**, choose **Register Telegram webhook**. Then message your bot with `/start` and try booking a slot. The webhook registration button calls Telegram using the production URL and secret configured above.

Stop the local `python server.py` polling process before registering the production webhook; Telegram allows only one update method for a bot at a time.

## Beneficiary bot

The bot supports booking an available sample slot, checking an active booking, cancelling a booking, booking again after cancellation, and viewing shop-reported stock. Shopkeepers can update booking statuses and stock in the dashboard; beneficiaries receive status messages for their Telegram bookings. Telegram users must start the bot before it can message them.

## Local notes

`server.py` remains a simple local prototype using `data.json` and Telegram long polling. The Vercel deployment uses the `api/` Python Functions and Postgres instead. `.env.example` lists the deployment variables, but local `.env` is ignored by Git.

This is a design prototype, not a production PDS service. It uses sample shop and stock data, does not verify ration eligibility, and is not connected to official government systems. Before operational use, add a production data policy, backups, and stronger multi-shop access controls.
