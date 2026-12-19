import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import '../../theme.dart';
import '../../config.dart';
import '../../models/app_user.dart';
import '../../services/auth_service.dart';
import '../../widgets/common.dart';
import 'package:url_launcher/url_launcher.dart';
import 'subscription_screen.dart';
import 'support_screen.dart';

class AccountScreen extends StatelessWidget {
  final AppUser user;
  const AccountScreen({super.key, required this.user});

  @override
  Widget build(BuildContext context) {
    final df = DateFormat('MMM d, yyyy');
    return Scaffold(
      appBar: AppBar(title: const Text('Account')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          SectionCard(
            child: Row(
              children: [
                CircleAvatar(
                  radius: 28,
                  backgroundColor: AppColors.navyElevated,
                  child: Text(
                    user.name.isEmpty
                        ? '?'
                        : user.name[0].toUpperCase(),
                    style: const TextStyle(
                        fontSize: 22,
                        color: AppColors.gold,
                        fontWeight: FontWeight.w800),
                  ),
                ),
                const SizedBox(width: 14),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(user.name.isEmpty ? 'Trader' : user.name,
                          style: const TextStyle(
                              fontSize: 16, fontWeight: FontWeight.w700)),
                      Text(user.email,
                          style: const TextStyle(color: AppColors.textMid)),
                    ],
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 16),
          SectionCard(
            title: 'Membership',
            child: Column(
              children: [
                _row('Plan',
                    user.plan == 'none' ? 'Free' : user.plan.toUpperCase()),
                _row(
                    'Status', user.isActive ? 'Active' : 'Inactive',
                    color: user.isActive ? AppColors.green : AppColors.red),
                if (user.expiry != null)
                  _row('Expires', df.format(user.expiry!)),
                const SizedBox(height: 12),
                SizedBox(
                  width: double.infinity,
                  child: ElevatedButton(
                    onPressed: () => Navigator.push(
                      context,
                      MaterialPageRoute(
                          builder: (_) =>
                              SubscriptionScreen(user: user)),
                    ),
                    child: Text(
                        user.isActive ? 'Renew / Change plan' : 'Upgrade'),
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 16),
          SectionCard(
            title: 'Support',
            child: Column(
              children: [
                ListTile(
                  contentPadding: EdgeInsets.zero,
                  leading: const Icon(Icons.support_agent, color: AppColors.gold),
                  title: const Text('AI Help (5 languages)'),
                  trailing: const Icon(Icons.chevron_right),
                  onTap: () => Navigator.push(context,
                      MaterialPageRoute(builder: (_) => const SupportScreen())),
                ),
                ListTile(
                  contentPadding: EdgeInsets.zero,
                  leading:
                      const Icon(Icons.chat, color: AppColors.green),
                  title: const Text('WhatsApp support'),
                  subtitle: const Text('+92 310 6000777'),
                  trailing: const Icon(Icons.chevron_right),
                  onTap: () => launchUrl(Uri.parse(AppConfig.supportWhatsapp),
                      mode: LaunchMode.externalApplication),
                ),
              ],
            ),
          ),
          const SizedBox(height: 16),
          OutlinedButton.icon(
            style: OutlinedButton.styleFrom(
              foregroundColor: AppColors.red,
              side: const BorderSide(color: AppColors.red),
              padding: const EdgeInsets.symmetric(vertical: 14),
            ),
            icon: const Icon(Icons.logout),
            label: const Text('Log out'),
            onPressed: () => AuthService().signOut(),
          ),
          const SizedBox(height: 20),
          Center(
            child: Text('${AppConfig.appName} v1.0.0',
                style:
                    const TextStyle(color: AppColors.textLow, fontSize: 12)),
          ),
        ],
      ),
    );
  }

  Widget _row(String k, String v, {Color? color}) => Padding(
        padding: const EdgeInsets.symmetric(vertical: 6),
        child: Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            Text(k, style: const TextStyle(color: AppColors.textMid)),
            Text(v,
                style: TextStyle(
                    fontWeight: FontWeight.w700,
                    color: color ?? AppColors.textHigh)),
          ],
        ),
      );
}
