import 'package:flutter/material.dart';
import '../../theme.dart';
import '../../config.dart';
import '../../models/app_user.dart';
import '../../services/auth_service.dart';
import '../../services/firestore_service.dart';
import '../../widgets/common.dart';

/// Owner home: headline numbers across all members.
class AdminOverviewScreen extends StatelessWidget {
  const AdminOverviewScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final fs = FirestoreService();
    return Scaffold(
      appBar: AppBar(
        title: const Text('Owner Dashboard'),
        actions: [
          IconButton(
            icon: const Icon(Icons.logout),
            onPressed: () => AuthService().signOut(),
          ),
        ],
      ),
      body: StreamBuilder<List<AppUser>>(
        stream: fs.watchAllMembers(),
        builder: (context, snap) {
          final members = snap.data ?? [];
          final active = members.where((m) => m.isActive).length;
          final monthly =
              members.where((m) => m.isActive && m.plan == 'monthly').length;
          final quarterly = members
              .where((m) => m.isActive && m.plan == 'quarterly')
              .length;
          final blocked = members.where((m) => m.blocked).length;

          return ListView(
            padding: const EdgeInsets.all(16),
            children: [
              Container(
                padding: const EdgeInsets.all(20),
                decoration: BoxDecoration(
                  gradient: kBrandGradient,
                  borderRadius: BorderRadius.circular(18),
                  border: Border.all(color: AppColors.gold, width: 1),
                ),
                child: Row(
                  children: [
                    const Icon(Icons.verified_user,
                        color: AppColors.gold, size: 36),
                    const SizedBox(width: 14),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          const Text('Owner access',
                              style: TextStyle(
                                  fontWeight: FontWeight.w800,
                                  fontSize: 16)),
                          Text(
                              'You control ${AppConfig.appName}. Only your account sees this panel.',
                              style: const TextStyle(
                                  color: AppColors.textMid)),
                        ],
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 16),
              Row(
                children: [
                  Expanded(
                      child: _stat('Total members',
                          members.length.toString(), AppColors.cyan)),
                  const SizedBox(width: 12),
                  Expanded(
                      child: _stat('Active', active.toString(),
                          AppColors.green)),
                ],
              ),
              const SizedBox(height: 12),
              Row(
                children: [
                  Expanded(
                      child: _stat('Monthly', monthly.toString(),
                          AppColors.gold)),
                  const SizedBox(width: 12),
                  Expanded(
                      child: _stat('Quarterly', quarterly.toString(),
                          AppColors.blue)),
                ],
              ),
              const SizedBox(height: 12),
              _stat('Blocked', blocked.toString(), AppColors.red),
              const SizedBox(height: 16),
              SectionCard(
                title: 'Quick guide',
                child: const Text(
                  'Members tab: activate / extend / block memberships.\n'
                  'Signals tab: broadcast Buy/Sell signals to everyone.\n\n'
                  'Memberships auto-expire on their date and the robot turns '
                  'off for that member automatically.',
                  style: TextStyle(color: AppColors.textMid, height: 1.6),
                ),
              ),
            ],
          );
        },
      ),
    );
  }

  Widget _stat(String label, String value, Color color) => Container(
        padding: const EdgeInsets.all(16),
        decoration: BoxDecoration(
          color: AppColors.navyCard,
          borderRadius: BorderRadius.circular(16),
          border: Border.all(color: AppColors.border),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(value,
                style: TextStyle(
                    fontSize: 26,
                    fontWeight: FontWeight.w800,
                    color: color)),
            const SizedBox(height: 2),
            Text(label,
                style: const TextStyle(color: AppColors.textMid)),
          ],
        ),
      );
}
