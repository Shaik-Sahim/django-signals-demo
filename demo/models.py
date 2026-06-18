from django.db import models


class DemoModel(models.Model):
    """The model whose post_save signal we'll be inspecting."""
    name = models.CharField(max_length=100)

    def __str__(self):
        return self.name


class SignalLog(models.Model):
    """
    A row gets written here *by the signal receiver itself*.
    We use this in the transaction test (Q3): if a rollback of the
    caller's transaction also undoes this row, the receiver was running
    inside that same transaction.
    """
    message = models.CharField(max_length=200)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.message
