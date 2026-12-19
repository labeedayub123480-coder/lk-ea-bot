import 'package:flutter/material.dart';
import 'package:firebase_auth/firebase_auth.dart';
import '../../theme.dart';
import '../../models/app_user.dart';
import '../member/dashboard_screen.dart';
import '../member/bot_control_screen.dart';
import '../member/scanner_screen.dart';
import 'admin_members_screen.dart';
import 'admin_signals_screen.dart';
import 'admin_overview_screen.dart';
import '../member/support_screen.dart';

/// The owner (you) sees this instead of the member shell. It has BOTH the
/// admin panel AND your own trading side (link broker, run the robot with
/// no deposit limit) — all inside one app.
class OwnerShell extends StatefulWidget {
  const OwnerShell({super.key});
  @override
  State<OwnerShell> createState() => _OwnerShellState();
}

class _OwnerShellState extends State<OwnerShell> {
  int _index = 0;

  /// The owner as a trading account: always "active", no limits (the server
  /// recognises the owner by OWNER_UID and skips the minimum deposit).
  AppUser get _ownerAsTrader {
    final u = FirebaseAuth.instance.currentUser!;
    return AppUser(
      uid: u.uid,
      email: u.email ?? '',
      name: 'Owner',
      plan: 'owner',
      expiry: DateTime(2099, 1, 1),
      blocked: false,
      createdAt: DateTime.now(),
    );
  }

  @override
  Widget build(BuildContext context) {
    final owner = _ownerAsTrader;
    final pages = [
      DashboardScreen(user: owner),       // your live account
      BotControlScreen(user: owner),      // link YOUR broker + run robot
      ScannerScreen(user: owner),         // AI chart scanner
      const AdminMembersScreen(),         // manage members
      const _AdminMore(),                 // signals + stats
    ];
    return Scaffold(
      body: pages[_index],
      bottomNavigationBar: NavigationBar(
        backgroundColor: AppColors.navyCard,
        indicatorColor: AppColors.gold.withOpacity(0.2),
        selectedIndex: _index,
        onDestinationSelected: (i) => setState(() => _index = i),
        destinations: const [
          NavigationDestination(
              icon: Icon(Icons.dashboard_outlined),
              selectedIcon: Icon(Icons.dashboard, color: AppColors.gold),
              label: 'Home'),
          NavigationDestination(
              icon: Icon(Icons.smart_toy_outlined),
              selectedIcon: Icon(Icons.smart_toy, color: AppColors.gold),
              label: 'Robot'),
          NavigationDestination(
              icon: Icon(Icons.radar_outlined),
              selectedIcon: Icon(Icons.radar, color: AppColors.gold),
              label: 'Scanner'),
          NavigationDestination(
              icon: Icon(Icons.group_outlined),
              selectedIcon: Icon(Icons.group, color: AppColors.gold),
              label: 'Members'),
          NavigationDestination(
              icon: Icon(Icons.admin_panel_settings_outlined),
              selectedIcon:
                  Icon(Icons.admin_panel_settings, color: AppColors.gold),
              label: 'Admin'),
        ],
      ),
    );
  }
}

/// "Admin" tab: broadcast signals + business stats, in sub-tabs.
class _AdminMore extends StatelessWidget {
  const _AdminMore();
  @override
  Widget build(BuildContext context) {
    return DefaultTabController(
      length: 3,
      child: Scaffold(
        appBar: AppBar(
          title: const Text('Admin'),
          bottom: const TabBar(
            indicatorColor: AppColors.gold,
            labelColor: AppColors.gold,
            unselectedLabelColor: AppColors.textMid,
            tabs: [Tab(text: 'Signals'), Tab(text: 'Overview'), Tab(text: 'Support')],
          ),
        ),
        body: const TabBarView(
          children: [AdminSignalsScreen(), AdminOverviewScreen(), SupportScreen()],
        ),
      ),
    );
  }
}
