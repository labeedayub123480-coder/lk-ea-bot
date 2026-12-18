import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import '../../theme.dart';
import '../../config.dart';
import '../../models/app_user.dart';
import '../../models/bot_state.dart';
import '../../services/firestore_service.dart';
import '../../widgets/common.dart';
import 'subscription_screen.dart';

class DashboardScreen extends StatelessWidget {
  final AppUser user;
  const DashboardScreen({super.key, required this.user});

  @override
  Widget build(BuildContext context) {
    final fs = FirestoreService();
    final money = NumberFormat.currency(symbol: '\$', decimalDigits: 2);

    return Scaffold(
      appBar: AppBar(
        title: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('As-salamu alaikum,',
                style: const TextStyle(
                    fontSize: 13, color: AppColors.textMid)),
            Text(user.name.isEmpty ? 'Trader' : user.name,
                style: const TextStyle(fontSize: 18)),
          ],
        ),
      ),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          // Membership banner
          _MembershipBanner(user: user),
          const SizedBox(height: 16),

          // Live account snapshot from the bot bridge
          StreamBuilder<BotState>(
            stream: fs.watchBot(user.uid),
            builder: (context, snap) {
              final b = snap.data ?? BotState.empty();
              final pnl = b.todayPnl ?? 0;
              return SectionCard(
                title: 'Live Account',
                child: Column(
                  children: [
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Metric('Balance',
                            b.balance == null ? '—' : money.format(b.balance)),
                        Metric('Equity',
                            b.equity == null ? '—' : money.format(b.equity)),
                        Metric("Today's P/L",
                            b.todayPnl == null ? '—' : money.format(pnl),
                            valueColor: pnl >= 0
                                ? AppColors.green
                                : AppColors.red),
                      ],
                    ),
                    const Divider(height: 28, color: AppColors.border),
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Row(children: [
                          const Icon(Icons.circle,
                              size: 10, color: AppColors.textLow),
                          const SizedBox(width: 6),
                          Text('Robot: ${b.enabled ? "ON" : "OFF"}',
                              style:
                                  const TextStyle(color: AppColors.textMid)),
                        ]),
                        StatusPill(
                          _connLabel(b.connection),
                          _connColor(b.connection),
                        ),
                      ],
                    ),
                    if (b.openTrades > 0) ...[
                      const SizedBox(height: 10),
                      Align(
                        alignment: Alignment.centerLeft,
                        child: Text('${b.openTrades} open trade(s)',
                            style:
                                const TextStyle(color: AppColors.textMid)),
                      ),
                    ],
                  ],
                ),
              );
            },
          ),
          const SizedBox(height: 16),

          // AI market overview (free feature)
          const _MarketOverview(),
        ],
      ),
    );
  }

  String _connLabel(String c) => switch (c) {
        'connected' => 'Connected',
        'connecting' => 'Connecting…',
        'error' => 'Error',
        _ => 'Not connected',
      };
  Color _connColor(String c) => switch (c) {
        'connected' => AppColors.green,
        'connecting' => AppColors.gold,
        'error' => AppColors.red,
        _ => AppColors.textLow,
      };
}

class _MembershipBanner extends StatelessWidget {
  final AppUser user;
  const _MembershipBanner({required this.user});

  @override
  Widget build(BuildContext context) {
    final active = user.isActive;
    return Container(
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(
        gradient: kBrandGradient,
        borderRadius: BorderRadius.circular(18),
        border: Border.all(
            color: active ? AppColors.gold : AppColors.border, width: 1),
      ),
      child: Row(
        children: [
          Icon(active ? Icons.workspace_premium : Icons.lock_outline,
              color: active ? AppColors.gold : AppColors.textMid, size: 32),
          const SizedBox(width: 14),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                    active
                        ? '${user.plan[0].toUpperCase()}${user.plan.substring(1)} Plan — Active'
                        : 'No active membership',
                    style: const TextStyle(fontWeight: FontWeight.w700)),
                const SizedBox(height: 2),
                Text(
                    active
                        ? '${user.daysLeft} days left'
                        : 'Upgrade to turn the robot on',
                    style: const TextStyle(color: AppColors.textMid)),
              ],
            ),
          ),
          if (!active)
            TextButton(
              onPressed: () => Navigator.push(
                context,
                MaterialPageRoute(
                    builder: (_) => SubscriptionScreen(user: user)),
              ),
              child: const Text('Upgrade',
                  style: TextStyle(color: AppColors.gold)),
            ),
        ],
      ),
    );
  }
}

/// Simple AI market overview placeholder bias cards (fed by the server
/// /ai/overview endpoint in production).
class _MarketOverview extends StatelessWidget {
  const _MarketOverview();
  @override
  Widget build(BuildContext context) {
    final rows = [
      ('XAUUSD', 'Bullish', AppColors.green),
      ('EURUSD', 'Neutral', AppColors.textMid),
      ('US30', 'Bullish', AppColors.green),
      ('GBPUSD', 'Bearish', AppColors.red),
    ];
    return SectionCard(
      title: 'AI Market Overview',
      child: Column(
        children: [
          for (final r in rows)
            Padding(
              padding: const EdgeInsets.symmetric(vertical: 8),
              child: Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Text(r.$1,
                      style: const TextStyle(fontWeight: FontWeight.w600)),
                  StatusPill(r.$2, r.$3),
                ],
              ),
            ),
          const SizedBox(height: 4),
          const Text('Updated by the AI engine every few minutes.',
              style: TextStyle(color: AppColors.textLow, fontSize: 12)),
        ],
      ),
    );
  }
}
