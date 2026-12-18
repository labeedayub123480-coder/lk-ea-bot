import 'package:cloud_firestore/cloud_firestore.dart';

/// A user record stored in Firestore under /users/{uid}.
class AppUser {
  final String uid;
  final String email;
  final String name;
  final String plan; // 'none' | 'monthly' | 'quarterly'
  final DateTime? expiry; // membership end; null = no active membership
  final bool blocked;
  final DateTime createdAt;

  AppUser({
    required this.uid,
    required this.email,
    required this.name,
    required this.plan,
    required this.expiry,
    required this.blocked,
    required this.createdAt,
  });

  bool get isActive =>
      !blocked &&
      plan != 'none' &&
      expiry != null &&
      expiry!.isAfter(DateTime.now());

  int get daysLeft {
    if (expiry == null) return 0;
    final d = expiry!.difference(DateTime.now()).inDays;
    return d < 0 ? 0 : d;
  }

  factory AppUser.fromDoc(String uid, Map<String, dynamic> d) {
    return AppUser(
      uid: uid,
      email: (d['email'] ?? '') as String,
      name: (d['name'] ?? '') as String,
      plan: (d['plan'] ?? 'none') as String,
      expiry: d['expiry'] is Timestamp
          ? (d['expiry'] as Timestamp).toDate()
          : null,
      blocked: (d['blocked'] ?? false) as bool,
      createdAt: d['createdAt'] is Timestamp
          ? (d['createdAt'] as Timestamp).toDate()
          : DateTime.now(),
    );
  }

  Map<String, dynamic> toDoc() => {
        'email': email,
        'name': name,
        'plan': plan,
        'expiry': expiry == null ? null : Timestamp.fromDate(expiry!),
        'blocked': blocked,
        'createdAt': Timestamp.fromDate(createdAt),
      };
}
