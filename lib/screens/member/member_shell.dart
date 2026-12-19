import 'package:flutter/material.dart';
import '../../theme.dart';
import '../../models/app_user.dart';
import 'dashboard_screen.dart';
import 'bot_control_screen.dart';
import 'scanner_screen.dart';
import 'signals_screen.dart';
import 'account_screen.dart';
import 'support_screen.dart';

/// Bottom-tab shell for a normal member.
class MemberShell extends StatefulWidget {
  final AppUser user;
  const MemberShell({super.key, required this.user});
  @override
  State<MemberShell> createState() => _MemberShellState();
}

class _MemberShellState extends State<MemberShell> {
  int _index = 0;

  @override
  Widget build(BuildContext context) {
    final pages = [
      DashboardScreen(user: widget.user),
      BotControlScreen(user: widget.user),
      ScannerScreen(user: widget.user),
      const SignalsScreen(),
      AccountScreen(user: widget.user),
      const SupportScreen(),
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
              icon: Icon(Icons.campaign_outlined),
              selectedIcon: Icon(Icons.campaign, color: AppColors.gold),
              label: 'Signals'),
          NavigationDestination(
              icon: Icon(Icons.person_outline),
              selectedIcon: Icon(Icons.person, color: AppColors.gold),
              label: 'Account'),
          NavigationDestination(
              icon: Icon(Icons.support_agent_outlined),
              selectedIcon: Icon(Icons.support_agent, color: AppColors.gold),
              label: 'Help'),
        ],
      ),
    );
  }
}
