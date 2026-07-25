from app.schemas import ReasonCode


REASON_CODES = {
    "4512": ReasonCode(
        code="4512",
        title="Multiple Processing",
        description="A single transaction was submitted more than once for payment.",
    ),
    "4513": ReasonCode(
        code="4513",
        title="Credit Not Presented",
        description="A promised or due credit has not been applied to the card member account.",
    ),
    "4553": ReasonCode(
        code="4553",
        title="Not as Described or Defective Merchandise",
        description="Goods or services materially differ from the merchant description or are defective.",
    ),
    "4554": ReasonCode(
        code="4554",
        title="Goods or Services Not Received",
        description="The card member did not receive the purchased goods or services.",
    ),
}

