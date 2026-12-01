# Extensions Flask partagees, definies ici a part pour eviter les imports circulaires
# entre la fabrique d'application et les modules (modeles, routes) qui en dependent.
from flask_sqlalchemy import SQLAlchemy

# Instance SQLAlchemy unique, liee a l'application plus tard via db.init_app(app)
db = SQLAlchemy()
