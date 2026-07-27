from PySide6.QtWidgets import QWidget, QFormLayout, QLineEdit, QDoubleSpinBox, QSpinBox, QPushButton


class ProductoForm(QWidget):
    """Formulario para capturar los datos de un producto nuevo."""

    def __init__(self, on_submit):
        super().__init__()
        self._on_submit = on_submit

        self.nombre_input = QLineEdit()
        self.precio_input = QDoubleSpinBox()
        self.precio_input.setMaximum(1_000_000)
        self.stock_input = QSpinBox()
        self.stock_input.setMaximum(1_000_000)
        self.peso_neto_input = QDoubleSpinBox()
        self.peso_neto_input.setMaximum(10_000)
        self.peso_neto_input.setSuffix(" g")

        boton_agregar = QPushButton("Agregar")
        boton_agregar.clicked.connect(self._emitir_submit)

        layout = QFormLayout(self)
        layout.addRow("Nombre:", self.nombre_input)
        layout.addRow("Precio:", self.precio_input)
        layout.addRow("Stock:", self.stock_input)
        layout.addRow("Peso neto:", self.peso_neto_input)
        layout.addRow(boton_agregar)

    def _emitir_submit(self):
        nombre = self.nombre_input.text().strip()
        if not nombre:
            return
        self._on_submit(
            nombre, self.precio_input.value(), self.stock_input.value(), self.peso_neto_input.value()
        )
        self.nombre_input.clear()
        self.precio_input.setValue(0)
        self.stock_input.setValue(0)
        self.peso_neto_input.setValue(0)
