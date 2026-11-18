# CourtPay Application User Guide 🏸

Welcome to **CourtPay**! This guide will help you manage your badminton group's finances like a pro. Whether you're an owner setting up a new group or a member tracking your spending, this is the place to start.

---

## 🏗️ Core Concepts

### 1. Groups (Tenants)
Everything in CourtPay happens within a **Group**. Each group has its own members, expenses, and balances. You can be part of multiple groups (e.g., "Saturday Smashers" and "Work Colleagues").

### 2. Members: Ghost vs. App Accounts
- **App Accounts**: Real users who have signed up with an email. They can log in to see their dashboard.
- **Ghost Members**: Placeholder members added by the group admin. Useful for tracking debt for people who haven't joined the app yet.
- **Auto-linking**: If a guest later registers with the same phone number, all their "Ghost" history is automatically moved to their new account.

### 3. The Balance System
Balances are simple:
- **Positive Balance**: The group owes you money (usually because you fronted an expense).
- **Negative Balance**: You owe the group money.
- **Goal**: Try to keep everyone's balance near zero!

---

## 🔄 The CourtPay Workflow

To understand how money moves in the system, follow this lifecycle from spending to settlement:

```mermaid
graph TD
    A[Activity Occurs] --> B[Create Cash Out]
    B --> C{Choose Split Type}

    C -- Equal --> D[Split evenly among all]
    C -- Custom --> E[Manually assign amounts]
    C -- Percentage --> F[Split by % share]

    D & E & F --> G[Select who paid]
    G --> H[Close Expense]

    H -- Payer --> I[Balance CREDITED +]
    H -- Participants --> J[Balance DEBITED -]

    I & J --> K[Negative Balance?]

    K -- Yes --> L[Member Tops Up]
    L -- SePay/Manual --> M[Verification]
    M --> N[Balance RESTORED +]

    K -- No --> O[Healthy Standing]
    N & O --> P[Settled / Zeroed]
```

---

## 🛠️ Step-by-Step Tutorial

### Step 1: Create your Group
If you're the organizer:
1. Click **"Create Group"** on the home page.
2. Give it a name (e.g., "Elite Badminton Club").
3. Go to **Settings** to find your **Invite Code**. Share this with your friends!

### Step 2: Set Up your Roster
1. Go to the **Community** tab.
2. Add your regular players. If they aren't on the app yet, add them as **Ghost Members**.
3. You can edit names and phone numbers here at any time.

### Step 3: Log your first Expense (Cash Out)
When you finish a session and need to split the cost:
1. Click **"New Cash Out"** (or ask the AI Assistant).
2. Enter the title (e.g., "Oct 14 Courts + Shuttles") and the total amount.
3. **Choose a Split Type**:
   - **Equal**: The simplest way—everyone pays the same share.
   - **Custom**: Manually enter who owes what (useful if some played longer).
   - **Percentage**: Split by percentage.
4. **Who Paid?**: Select the person who actually tapped their card or paid cash. Their balance will go **UP**, while everyone else's goes **DOWN**.

### Step 4: Settle Debts (Transfers)
When a member pays the host back:
1. Go to **Transfers**.
2. Record the amount from the payer to the receiver.
3. This "zeroes out" the debt between those two people.

### Step 5: Automate with SePay (Highly Recommended)
Tired of manual verification?
1. Go to **Settings > Bank Config**.
2. Link your bank account via **SePay**.
3. When members transfer money with their phone number in the memo, CourtPay will automatically detect, verify, and update their balance instantly.

---

## 🤖 Using the AI Assistant

The AI Assistant is your "Financial Secretary." It lives in the sidebar and is aware of your group's history and members.

### What it can do:
- **Instant Expense Logging**: Instead of typing into 10 fields, just say: *"Court fee 500k, split between me, Tuan, and Hung. Tuan paid."*
- **Complex Scenarios**: *"I bought 3 tubes of shuttles. Tuan took 1 tube, I took 2. Split accordingly."*
- **Balance Inquiries**: *"How much does Tuan owe me?"* or *"Give me a summary of last month's spending."*
- **Receipt Scanning**: Upload a photo of a receipt. The AI will read the date, amount, and items, and ask you who to split them with.
- **QR Code Generation**: Ask *"How can Tuan pay me back?"* and the AI will generate a VietQR code with your bank details and the exact amount pre-filled.

---

## 🚀 Deep Dive: Pro Features

### 1. Automated Payments (SePay)
SePay turns CourtPay into a "hands-off" system. When a member transfers money to your bank:
- **Matching**: SePay sends a notification to CourtPay. We match the **phone number** or **full name** in the transfer content to a member in your group.
- **Auto-Verification**: If a match is found, the payment is marked "Verified" instantly, and the member's balance is updated without the admin doing anything.
- **Manual Backup**: If the AI can't match the person, the admin gets a notification to "Claim" the payment.

### 2. Recurring Expenses
Perfect for monthly shuttle fees or weekly court bookings:
- **Set it & Forget it**: Set an expense to repeat every Tuesday or every 1st of the month.
- **Auto-Split**: The system will automatically create the "Cash Out" and apply the split to the selected participants on schedule.
- **Pause/Resume**: Easily pause recurring costs during holidays or group breaks.

### 3. Debt Simplification (The "Netting" Algorithm)
In large groups, debts can get messy (A owes B, B owes C, C owes A). CourtPay runs a simplification algorithm that:
- **Minimizes Transfers**: It calculates the most efficient path for everyone to reach zero.
- **Example**: Instead of 5 people each paying the host, the algorithm might suggest that Player A (who owes money) pays Player B (who is owed money), reducing the total number of transfers needed.

---

## 📊 Reading Reports
- **Dashboard**: A quick glance at your current standing.
- **Finance**: Your personal history of payments and expenses.
- **Reports**: Advanced charts showing spending trends and simplified debt relationships (who owes whom).

---

## ❓ Frequently Asked Questions

**Q: Can I change who paid for an expense later?**  
A: Yes, you can edit or even delete a Cash Out. The system will automatically reverse and recalculate all affected balances.

**Q: What if someone only played for 1 hour while others played for 2?**  
A: Use a **Custom Split** when creating the Cash Out to adjust their share manually.

**Q: Is my data safe?**  
A: Every action is logged in the **Activity History**, so you can always see who made changes and when.
