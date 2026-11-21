import uuid
from datetime import datetime

import factory

from backend.models.order_status import OrderStatuses
from backend.models.order_status_history import OrderStatusHistory


class OrderStatusHistoryFactory(factory.Factory):
    class Meta:
        model = OrderStatusHistory

    id = factory.LazyFunction(uuid.uuid4)
    order_id = uuid.UUID("00000000-0000-0000-0000-000000000003")
    from_status = OrderStatuses.NEW
    to_status = OrderStatuses.PRINTING
    changed_by_user_id = uuid.UUID("00000000-0000-0000-0000-000000000001")
    created_at = factory.LazyFunction(datetime.now)

    @classmethod
    def create(cls, session=None, **kwargs):
        instance = cls.build(**kwargs)
        if session is not None:
            session.add(instance)
            session.flush()
            session.refresh(instance)
        return instance
