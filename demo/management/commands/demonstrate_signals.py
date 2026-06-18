import threading
import time

from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models.signals import post_save

from demo.models import DemoModel, SignalLog


class Command(BaseCommand):
    help = "Runs three experiments that prove how Django's post_save signal behaves by default."

    def handle(self, *args, **options):
        self.stdout.write(self.style.MIGRATE_HEADING(
            "\n================ Q1: Synchronous or asynchronous? ================"))
        self.demo_synchronous()

        self.stdout.write(self.style.MIGRATE_HEADING(
            "\n================ Q2: Same thread as the caller? ================"))
        self.demo_same_thread()

        self.stdout.write(self.style.MIGRATE_HEADING(
            "\n================ Q3: Same DB transaction as the caller? ================"))
        self.demo_same_transaction()

    # ------------------------------------------------------------------
    # Q1
    # ------------------------------------------------------------------
    def demo_synchronous(self):
        """
        The connected receiver (see demo/signals.py) sleeps for 3 seconds
        whenever a DemoModel named 'sleep_test' is saved.

        If .create() is synchronous, the call below cannot return in less
        than ~3 seconds, because Python has to finish running the receiver
        before control returns to this line.
        """
        DemoModel.objects.filter(name='sleep_test').delete()

        self.stdout.write("[caller] calling DemoModel.objects.create(name='sleep_test') ...")
        start = time.perf_counter()
        DemoModel.objects.create(name='sleep_test')
        elapsed = time.perf_counter() - start
        self.stdout.write(f"[caller] .create() returned after {elapsed:.2f} seconds")

        if elapsed >= 3:
            self.stdout.write(self.style.SUCCESS(
                "CONCLUSION: the caller was blocked for >= 3 seconds, i.e. exactly as long "
                "as the receiver's sleep(). The caller could not have continued past the "
                ".create() line until the receiver finished. Signals are SYNCHRONOUS by default."
            ))
        else:
            self.stdout.write(self.style.ERROR(
                "CONCLUSION: the caller returned before the receiver's sleep() finished, "
                "which would indicate asynchronous execution."
            ))

    # ------------------------------------------------------------------
    # Q2
    # ------------------------------------------------------------------
    def demo_same_thread(self):
        """
        We record the caller's thread ID, then temporarily attach a second
        receiver that records its own thread ID into a shared dict. If both
        IDs match, the receiver executed on the same thread as the caller.
        """
        DemoModel.objects.filter(name='thread_test').delete()

        caller_thread_id = threading.get_ident()
        self.stdout.write(f"[caller] running on thread ID {caller_thread_id}")

        captured = {}

        def capture_receiver_thread(sender, instance, created, **kwargs):
            captured['thread_id'] = threading.get_ident()

        post_save.connect(
            capture_receiver_thread,
            sender=DemoModel,
            weak=False,
            dispatch_uid='thread_capture_receiver',
        )
        try:
            DemoModel.objects.create(name='thread_test')
        finally:
            post_save.disconnect(
                capture_receiver_thread,
                sender=DemoModel,
                dispatch_uid='thread_capture_receiver',
            )

        receiver_thread_id = captured.get('thread_id')
        self.stdout.write(f"[receiver] ran on thread ID {receiver_thread_id}")

        if receiver_thread_id == caller_thread_id:
            self.stdout.write(self.style.SUCCESS(
                "CONCLUSION: caller and receiver report the IDENTICAL thread ID. "
                "Signals run in the SAME THREAD as the caller by default."
            ))
        else:
            self.stdout.write(self.style.ERROR(
                "CONCLUSION: thread IDs differ -- the receiver ran on a different thread."
            ))

    # ------------------------------------------------------------------
    # Q3
    # ------------------------------------------------------------------
    def demo_same_transaction(self):
        """
        Inside transaction.atomic(), we create a DemoModel (which triggers
        the receiver to write a SignalLog row -- see demo/signals.py), then
        we deliberately raise an exception to force a rollback of the
        WHOLE block.

        If the SignalLog row written by the receiver disappears along with
        the DemoModel row the caller created, the receiver's write must
        have been part of the same, still-open transaction -- otherwise it
        would have already been committed independently and would survive.
        """
        DemoModel.objects.filter(name='rollback_test').delete()
        SignalLog.objects.filter(message='signal_for_rollback_test').delete()

        self.stdout.write("[caller] entering transaction.atomic() block ...")
        try:
            with transaction.atomic():
                DemoModel.objects.create(name='rollback_test')
                self.stdout.write(
                    "[caller] DemoModel created, receiver should have written a SignalLog row"
                )
                self.stdout.write("[caller] now raising an exception to force a rollback ...")
                raise RuntimeError("forced rollback for the transaction test")
        except RuntimeError:
            self.stdout.write("[caller] exception caught, atomic() block rolled back")

        demo_row_survived = DemoModel.objects.filter(name='rollback_test').exists()
        log_row_survived = SignalLog.objects.filter(message='signal_for_rollback_test').exists()

        self.stdout.write(f"[check] DemoModel('rollback_test') still in DB? {demo_row_survived}")
        self.stdout.write(f"[check] SignalLog('signal_for_rollback_test') still in DB? {log_row_survived}")

        if not demo_row_survived and not log_row_survived:
            self.stdout.write(self.style.SUCCESS(
                "CONCLUSION: the receiver's row was rolled back together with the caller's row. "
                "Signals run in the SAME DATABASE TRANSACTION as the caller by default."
            ))
        else:
            self.stdout.write(self.style.ERROR(
                "CONCLUSION: the receiver's row survived the rollback, meaning it was committed "
                "independently of the caller's transaction."
            ))
