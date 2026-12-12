# -*- coding: utf-8 -*-
from PySide6.QtWidgets import QLabel, QVBoxLayout, QHBoxLayout, QWidget, QPushButton
from styles import PAGE_TITLE_STYLE


class OrdersPage(QWidget):
    def __init__(self, orders_repo=None):
        super().__init__()
        self.orders_repo = orders_repo
        self._setup_ui()

    def _setup_ui(self):
        orders_layout = QVBoxLayout(self)
        orders_layout.setContentsMargins(15, 15, 15, 15)

        # Верхняя панель: заголовок + кнопка «Добавить заказ»
        top_layout = QHBoxLayout()
        lbl_ord = QLabel("Список заказов")
        lbl_ord.setStyleSheet(PAGE_TITLE_STYLE)

        self.add_order_btn = QPushButton("Добавить заказ")
        self.add_order_btn.clicked.connect(self.open_add_order_dialog)

        top_layout.addWidget(lbl_ord)
        top_layout.addStretch()
        top_layout.addWidget(self.add_order_btn)

        orders_layout.addLayout(top_layout)
        orders_layout.addStretch()

    def open_add_order_dialog(self):
        main_win = self.window()
        if hasattr(main_win, "open_add_order_dialog"):
            getattr(main_win, "open_add_order_dialog")()
