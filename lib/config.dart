/// Central app configuration for LK EA BOT.
///
/// You (the owner) set these values once. Nothing here is secret enough
/// to leak to members EXCEPT nothing — real secrets (MetaApi token,
/// broker passwords) live on the server, never in this app.
class AppConfig {
  /// The owner (your) Firebase Auth UID. Only this account sees the
  /// hidden Admin panel. Fill this in AFTER you sign up once with your
  /// own email — see docs/SETUP_URDU.md step 6.
  static const String ownerUid = 'ge9Z8a9NXkVJn50p8g4Yy5jRd363';

  /// Your backend bridge base URL (the cloud service that actually
  /// talks to MT5 via MetaApi). Example: https://lk-ea-bot.onrender.com
  static const String apiBaseUrl = 'https://lk-ea-bot.onrender.com';

  /// Branding
  static const String appName = 'LK EA BOT';
  static const String tagline = 'AI Trading Intelligence';
  static const String supportTelegram = 'https://t.me/your_channel';
  static const String supportWhatsapp = 'https://wa.me/923106000777';

  /// Membership plans (prices are display-only; real activation is manual
  /// from the Admin panel, or via your payment flow).
  static const plans = <PlanInfo>[
    PlanInfo(
      id: 'monthly',
      title: 'Monthly',
      days: 30,
      price: 'PKR 3,000 / month',
    ),
    PlanInfo(
      id: 'quarterly',
      title: 'Quarterly',
      days: 90,
      price: 'PKR 7,500 / 3 months',
    ),
  ];

  /// Trading guardrails exposed in the app (the server enforces the real
  /// limits — these are the defaults shown to members).
  static const double defaultRiskPercent = 1.0; // % of balance per trade
  static const double maxRiskPercent = 3.0;
  static const double dailyLossLockPercent = 5.0; // stop for the day
  static const double dailyProfitTargetPercent = 10.0; // stop for the day

  /// Minimum broker balance a member needs to run the robot. The owner
  /// account has no limit (enforced on the server by OWNER_UID).
  static const int minDepositUsd = 100;
}

class PlanInfo {
  final String id;
  final String title;
  final int days;
  final String price;
  const PlanInfo({
    required this.id,
    required this.title,
    required this.days,
    required this.price,
  });
}
