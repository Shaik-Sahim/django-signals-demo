import threading
import time

from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import DemoModel, SignalLog


@receiver(post_save, sender=DemoModel)
def demo_model_post_save(sender, instance, created, **kwargs):
    """
    One receiver, reused for all three proofs:

    - Always prints the thread ID it's running on (used by the Q2 test).
    - Sleeps for 3 seconds ONLY when triggered with name='sleep_test'
      (used by the Q1 test to prove the caller blocks on it).
    - Always writes a SignalLog row tagged with the triggering instance's
      name (used by the Q3 test to check whether a rollback of the
      caller's transaction also rolls back what the receiver wrote).
    """
    print(f"    [receiver] post_save fired for '{instance.name}', "
          f"running on thread ID {threading.get_ident()}")

    if instance.name == 'sleep_test':
        print("    [receiver] sleeping for 3 seconds...")
        time.sleep(3)
        print("    [receiver] done sleeping")

    SignalLog.objects.create(message=f"signal_for_{instance.name}")
