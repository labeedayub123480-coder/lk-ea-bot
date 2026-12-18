import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import '../../theme.dart';
import '../../config.dart';
import '../../models/app_user.dart';
import '../../services/firestore_service.dart';
import '../../widgets/common.dart';

/// Owner: list every member, activate/extend/block/cancel their plan.
class AdminMembersScreen extends StatefulWidget {
  const AdminMembersScreen({super.key});
  @override
  State<AdminMembersScreen> createState() => _AdminMembersScreenState();
}

class _AdminMembersScreenState extends State<AdminMembersScreen> {
  final _fs = FirestoreService();
  final _search = TextEditingController();
  String _q = '';

  @override
  Widget build(BuildContext context) {
    final df = DateFormat('MMM d, yyyy');
    return Scaffold(
      appBar: AppBar(title: const Text('Members')),
      body: Column(
        children: [
          Padding(
            padding: const EdgeInsets.all(16),
            child: TextField(
              controller: _search,
              onChanged: (v) => setState(() => _q = v.toLowerCase()),
              decoration: const InputDecoration(
                hintText: 'Search by name or email',
                prefixIcon: Icon(Icons.search),
              ),
            ),
          ),
          Expanded(
            child: StreamBuilder<List<AppUser>>(
              stream: _fs.watchAllMembers(),
              builder: (context, snap) {
                if (!snap.hasData) {
                  return const Center(
                      child: CircularProgressIndicator());
                }
                var members = snap.data!;
                if (_q.isNotEmpty) {
                  members = members
                      .where((m) =>
                          m.name.toLowerCase().contains(_q) ||
                          m.email.toLowerCase().contains(_q))
                      .toList();
                }
                if (members.isEmpty) {
                  return const Center(
                    child: Text('No members found',
                        style: TextStyle(color: AppColors.textMid)),
                  );
                }
                return ListView.separated(
                  padding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
                  itemCount: members.length,
                  separatorBuilder: (_, __) => const SizedBox(height: 10),
                  itemBuilder: (_, i) {
                    final m = members[i];
                    return SectionCard(
                      padding: const EdgeInsets.all(14),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Row(
                            children: [
                              Expanded(
                                child: Column(
                                  crossAxisAlignment:
                                      CrossAxisAlignment.start,
                                  children: [
                                    Text(
                                        m.name.isEmpty
                                            ? '(no name)'
                                            : m.name,
                                        style: const TextStyle(
                                            fontWeight: FontWeight.w700)),
                                    Text(m.email,
                                        style: const TextStyle(
                                            color: AppColors.textMid,
                                            fontSize: 13)),
                                  ],
                                ),
                              ),
                              StatusPill(
                                m.blocked
                                    ? 'Blocked'
                                    : (m.isActive ? 'Active' : 'Inactive'),
                                m.blocked
                                    ? AppColors.red
                                    : (m.isActive
                                        ? AppColors.green
                                        : AppColors.textLow),
                              ),
                            ],
                          ),
                          const SizedBox(height: 8),
                          Text(
                            m.plan == 'none'
                                ? 'No plan'
                                : '${m.plan.toUpperCase()} • '
                                    '${m.expiry != null ? "exp ${df.format(m.expiry!)} (${m.daysLeft}d)" : ""}',
                            style: const TextStyle(
                                color: AppColors.textMid, fontSize: 13),
                          ),
                          const SizedBox(height: 10),
                          Wrap(
                            spacing: 8,
                            runSpacing: 8,
                            children: [
                              _chip('Monthly',
                                  () => _activate(m, 'monthly', 30)),
                              _chip('Quarterly',
                                  () => _activate(m, 'quarterly', 90)),
                              _chip('+30 days',
                                  () => _activate(m, m.plan == 'none' ? 'monthly' : m.plan, 30),
                                  color: AppColors.cyan),
                              _chip(m.blocked ? 'Unblock' : 'Block',
                                  () => _fs.setBlocked(m.uid, !m.blocked),
                                  color: AppColors.red),
                            ],
                          ),
                        ],
                      ),
                    );
                  },
                );
              },
            ),
          ),
        ],
      ),
    );
  }

  Widget _chip(String label, VoidCallback onTap, {Color? color}) {
    return ActionChip(
      label: Text(label,
          style: TextStyle(
              color: color ?? AppColors.gold,
              fontWeight: FontWeight.w600,
              fontSize: 13)),
      backgroundColor: (color ?? AppColors.gold).withOpacity(0.12),
      side: BorderSide(color: (color ?? AppColors.gold).withOpacity(0.5)),
      onPressed: onTap,
    );
  }

  Future<void> _activate(AppUser m, String plan, int days) async {
    final planTitle =
        AppConfig.plans.firstWhere((p) => p.id == plan,
                orElse: () => AppConfig.plans.first).title;
    final ok = await showDialog<bool>(
      context: context,
      builder: (_) => AlertDialog(
        backgroundColor: AppColors.navyCard,
        title: const Text('Confirm'),
        content: Text(
            'Activate $planTitle ($days days) for ${m.email}?'),
        actions: [
          TextButton(
              onPressed: () => Navigator.pop(context, false),
              child: const Text('Cancel')),
          ElevatedButton(
              onPressed: () => Navigator.pop(context, true),
              child: const Text('Activate')),
        ],
      ),
    );
    if (ok != true) return;
    await _fs.activateMembership(m.uid, plan, days);
    if (mounted) showOk(context, 'Membership activated');
  }
}
