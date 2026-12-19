import 'package:cloud_firestore/cloud_firestore.dart';
import '../models/app_user.dart';
import '../models/bot_state.dart';
import '../models/signal.dart';

/// All reads/writes to Firestore in one place.
class FirestoreService {
  final _db = FirebaseFirestore.instance;

  // ---- current user ----
  Stream<AppUser?> watchUser(String uid) => _db
      .collection('users')
      .doc(uid)
      .snapshots()
      .map((s) => s.exists ? AppUser.fromDoc(uid, s.data()!) : null);

  // ---- bot state ----
  /// Owner: every linked broker account with its live status.
  Stream<List<Map<String, dynamic>>> watchAccounts(String uid) => _db
      .collection('bots')
      .doc(uid)
      .collection('accounts')
      .snapshots()
      .map((q) => q.docs.map((d) => {'id': d.id, ...d.data()}).toList());

  Stream<BotState> watchBot(String uid) => _db
      .collection('bots')
      .doc(uid)
      .snapshots()
      .map((s) => s.exists ? BotState.fromDoc(s.data()!) : BotState.empty());

  Future<void> saveBotSettings(String uid, BotState state) => _db
      .collection('bots')
      .doc(uid)
      .set(state.toSettings(), SetOptions(merge: true));

  // ---- signals ----
  Stream<List<Signal>> watchSignals({int limit = 50}) => _db
      .collection('signals')
      .orderBy('createdAt', descending: true)
      .limit(limit)
      .snapshots()
      .map((q) => q.docs.map((d) => Signal.fromDoc(d.id, d.data())).toList());

  Future<void> addSignal(Signal s) =>
      _db.collection('signals').add(s.toDoc());

  Future<void> deleteSignal(String id) =>
      _db.collection('signals').doc(id).delete();

  // ---- admin: members ----
  Stream<List<AppUser>> watchAllMembers() => _db
      .collection('users')
      .orderBy('createdAt', descending: true)
      .snapshots()
      .map((q) => q.docs.map((d) => AppUser.fromDoc(d.id, d.data())).toList());

  Future<void> activateMembership(
      String uid, String plan, int days) async {
    final expiry = DateTime.now().add(Duration(days: days));
    await _db.collection('users').doc(uid).update({
      'plan': plan,
      'expiry': Timestamp.fromDate(expiry),
      'blocked': false,
    });
  }

  Future<void> setBlocked(String uid, bool blocked) =>
      _db.collection('users').doc(uid).update({'blocked': blocked});

  Future<void> cancelMembership(String uid) =>
      _db.collection('users').doc(uid).update({
        'plan': 'none',
        'expiry': null,
      });
}
