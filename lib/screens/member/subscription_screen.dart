import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';
import '../../theme.dart';
import '../../config.dart';
import '../../models/app_user.dart';
import '../../widgets/common.dart';

/// Shows Monthly / Quarterly plans. Payment is confirmed manually by the
/// owner from the Admin panel (or via your payment flow), then the owner
/// activates the plan — so there is no in-app charge here.
class SubscriptionScreen extends StatelessWidget {
  final AppUser user;
  const SubscriptionScreen({super.key, required this.user});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Membership')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          const Text('Choose a plan',
              style: TextStyle(fontSize: 20, fontWeight: FontWeight.w800)),
          const SizedBox(height: 4),
          const Text('Unlock the 24/7 robot, scanner and signals.',
              style: TextStyle(color: AppColors.textMid)),
          const SizedBox(height: 20),
          for (final p in AppConfig.plans) _planCard(context, p),
          const SizedBox(height: 8),
          SectionCard(
            title: 'How to pay',
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text(
                    '1. Tap "Get this plan" to message us.\n'
                    '2. Send payment (JazzCash / Easypaisa / bank).\n'
                    '3. We activate your membership — it turns on instantly.',
                    style: TextStyle(color: AppColors.textMid, height: 1.6)),
                const SizedBox(height: 12),
                OutlinedButton.icon(
                  style: OutlinedButton.styleFrom(
                    foregroundColor: AppColors.cyan,
                    side: const BorderSide(color: AppColors.cyan),
                  ),
                  icon: const Icon(Icons.support_agent),
                  label: const Text('Contact support'),
                  onPressed: () => _open(AppConfig.supportWhatsapp),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _planCard(BuildContext context, PlanInfo p) {
    final featured = p.id == 'quarterly';
    return Container(
      margin: const EdgeInsets.only(bottom: 14),
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(
        gradient: featured ? kBrandGradient : null,
        color: featured ? null : AppColors.navyCard,
        borderRadius: BorderRadius.circular(18),
        border: Border.all(
            color: featured ? AppColors.gold : AppColors.border,
            width: featured ? 1.5 : 1),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Text(p.title,
                  style: const TextStyle(
                      fontSize: 18, fontWeight: FontWeight.w800)),
              if (featured) ...[
                const SizedBox(width: 10),
                const StatusPill('Best value', AppColors.gold),
              ],
            ],
          ),
          const SizedBox(height: 6),
          Text(p.price,
              style: const TextStyle(
                  fontSize: 22,
                  color: AppColors.gold,
                  fontWeight: FontWeight.w800)),
          const SizedBox(height: 4),
          Text('${p.days} days of full access',
              style: const TextStyle(color: AppColors.textMid)),
          const SizedBox(height: 14),
          SizedBox(
            width: double.infinity,
            child: ElevatedButton(
              onPressed: () => _open(
                  '${AppConfig.supportWhatsapp}?text=I want the ${p.title} plan for LK EA BOT (${user.email})'),
              child: const Text('Get this plan'),
            ),
          ),
        ],
      ),
    );
  }

  Future<void> _open(String url) async {
    final uri = Uri.parse(url);
    if (await canLaunchUrl(uri)) {
      await launchUrl(uri, mode: LaunchMode.externalApplication);
    }
  }
}
