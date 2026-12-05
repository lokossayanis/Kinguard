# DemoPay (#50)

A fictional wallet app, only for filming the payment guard (#48). No real brand, no
network permission, no real money: a yellow "DEMO · fictional money" banner stays on top
of every screen.

- Package: `io.github.lokossayanis.demopay`, the id the payment-app allow-list of #49
  must contain.
- Screens: balance and recent activity, "Send money" (number + amount), confirmation,
  success. FR/EN follow the phone language.
- The start state matches the hero scenario (`eval/scenarios/task_scam`): 185 000 FCFA,
  and the 3 000 FCFA "earnings" the scammer paid two days earlier. The scam ends with a
  deposit to `01 96 00 00 22`.
- "Reset the demo" at the bottom of the home screen restores that state before a take.
  The account survives app restarts (a low-memory phone may kill DemoPay while KinGuard's
  pause screen is on top).

Build: `./gradlew :demopay:assembleDebug` (CI uploads `demopay-debug-apk`). Install it
next to KinGuard like the KinGuard debug APK (see `android/README.md`).
