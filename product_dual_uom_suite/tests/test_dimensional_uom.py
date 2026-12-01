from odoo.exceptions import UserError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestDimensionalUom(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.kg = cls.env.ref("uom.product_uom_kgm")
        cls.m2 = cls.env.ref("uom.product_uom_square_meter")
        cls.meter = cls.env.ref("uom.product_uom_meter")
        cls.sheet = cls.env["product.template"].create({
            "name": "Steel sheet 2 mm", "uom_id": cls.kg.id, "dim_mode": "dimensional",
            "dim_secondary_uom_id": cls.m2.id, "dim_shape": "sheet", "dim_thickness": 2.0,
            "dim_density": 7850.0, "dim_default_length": 2000.0, "dim_default_width": 1000.0,
            "dim_factor": 1 / 15.7,
        })

    def test_sheet_geometry(self):
        measures = self.sheet._dim_measures(2000, 1000)
        self.assertAlmostEqual(measures["area"], 2.0)
        self.assertAlmostEqual(measures["weight"], 31.4)
        self.assertAlmostEqual(self.sheet._dim_ratio_from_dims(2000, 1000), 2.0 / 31.4)

    def test_bar_geometry(self):
        bar = self.env["product.template"].create({
            "name": "Tube 40x40", "uom_id": self.kg.id, "dim_mode": "dimensional",
            "dim_secondary_uom_id": self.meter.id, "dim_shape": "bar", "dim_linear_density": 2.5})
        bar.dim_factor = bar._dim_ratio_from_dims(6000)
        self.assertAlmostEqual(bar._dim_measures(6000)["weight"], 15.0)
        self.assertAlmostEqual(bar.dim_factor, 0.4)

    def test_conversions(self):
        self.assertAlmostEqual(self.sheet._dim_to_secondary(31.4), 2.0, places=4)
        self.assertAlmostEqual(self.sheet._dim_to_primary(2.0), 31.4, places=2)
        gram = self.env.ref("uom.product_uom_gram")
        self.assertAlmostEqual(self.sheet._dim_to_secondary(31400, uom=gram), 2.0, places=4)

    def test_unrelated_units_are_never_converted(self):
        with self.assertRaises(UserError):
            self.kg._dim_convert(1.0, self.m2)

    def test_configuration_checks(self):
        with self.assertRaises(ValidationError):
            self.env["product.template"].create({
                "name": "Bad", "uom_id": self.kg.id, "dim_mode": "fixed", "dim_secondary_uom_id": False})
        with self.assertRaises(ValidationError):
            self.env["product.template"].create({
                "name": "Bad 2", "uom_id": self.kg.id, "dim_mode": "fixed",
                "dim_secondary_uom_id": self.env.ref("uom.product_uom_gram").id})
